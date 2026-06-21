"""
loader.py — Data loader for the GRC Exception & Policy Waiver system.

Reads exception_registry.csv and exception_labels.csv, computes derived
columns, and inserts everything into the SQLite database created by
DatabaseManager.

Usage:
    from src.database import DatabaseManager
    from src.loader import DataLoader
    import config

    db = DatabaseManager()
    db.init_db()
    loader = DataLoader(db)
    loader.run_all("data/exception_registry.csv", "data/exception_labels.csv")
"""

import datetime
import os
import sys

if hasattr(sys.stdout, 'reconfigure'):
    sys.stdout.reconfigure(encoding='utf-8')
if hasattr(sys.stderr, 'reconfigure'):
    sys.stderr.reconfigure(encoding='utf-8')

import pandas as pd

# Ensure project root is on sys.path for config imports
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from src.database import DatabaseManager

# Fixed reference date for reproducible results
from config import get_reference_date
REFERENCE_DATE = get_reference_date()

# Map CSV status values to lifecycle current_state values
STATUS_TO_STATE = {
    "ACTIVE": "ACTIVE",
    "EXPIRED": "EXPIRED",
    "REVOKED": "REVOKED",
    "PENDING_REVIEW": "REVIEWED",
    "RENEWAL_REQUESTED": "RENEWAL_REQUESTED",
    # Additional states present in the generated data
    "REVIEWED": "REVIEWED",
    "APPROVED": "APPROVED",
    "RE_APPROVED": "RE_APPROVED",
    "REQUESTED": "REQUESTED",
}

# Map anomaly types to severity levels for the risk_scores table
ANOMALY_SEVERITY = {
    "EXPIRED_ACTIVE_EXCEPTION": "HIGH",
    "CRITICAL_RISK_EXCEPTION": "CRITICAL",
    "LONG_RUNNING_EXCEPTION": "MEDIUM",
    "HIGH_RISK_LONG_EXCEPTION": "HIGH",
    "STALLED_REVIEW": "MEDIUM",
}

COLUMN_ALIASES = {
    # Our standard name  : [possible names in official CSV]
    "exception_id":   ["exception_id", "id", "exc_id",
                       "exception_id", "EXC_ID", "record_id"],
    "type":           ["type", "exception_type", "category",
                       "exception_category", "waiver_type"],
    "requester":      ["requester", "requested_by",
                       "requestor", "user", "employee", "owner", "requester_name"],
    "approver":       ["approver", "approved_by",
                       "approver_name", "manager"],
    "justification":  ["justification", "reason", "notes",
                       "business_reason", "justification_text",
                       "rationale"],
    "start_date":     ["start_date", "created_date",
                       "request_date", "date_created",
                       "created_at", "from_date"],
    "end_date":       ["end_date", "expiry_date",
                       "expiration_date", "expires_on",
                       "valid_until", "to_date"],
    "status":         ["status", "exception_status",
                       "current_status", "state"],
    "risk_level":     ["risk_level", "risk", "severity",
                       "risk_rating", "risk_score_label",
                       "priority"],
}

REQUIRED_COLUMNS = [
    "exception_id", "type", "requester", "approver",
    "start_date", "end_date", "status", "risk_level"
]

OPTIONAL_COLUMNS = ["justification"]

STATUS_ALIASES = {
    # Normalize status values to our standard set
    "active":             "ACTIVE",
    "open":               "ACTIVE",
    "live":               "ACTIVE",
    "approved":           "ACTIVE",
    "expired":            "EXPIRED",
    "closed":             "EXPIRED",
    "done":               "EXPIRED",
    "revoked":            "REVOKED",
    "cancelled":          "REVOKED",
    "canceled":           "REVOKED",
    "withdrawn":          "REVOKED",
    "rejected":           "REVOKED",
    "pending":            "PENDING_REVIEW",
    "pending_review":     "PENDING_REVIEW",
    "under_review":       "PENDING_REVIEW",
    "in_review":          "PENDING_REVIEW",
    "review":             "PENDING_REVIEW",
    "renewal_requested":  "RENEWAL_REQUESTED",
    "renewal":            "RENEWAL_REQUESTED",
    "renewing":           "RENEWAL_REQUESTED",
    "pending_renewal":    "RENEWAL_REQUESTED",
}

RISK_LEVEL_ALIASES = {
    "critical":   "CRITICAL",
    "crit":       "CRITICAL",
    "very_high":  "CRITICAL",
    "high":       "HIGH",
    "h":          "HIGH",
    "medium":     "MEDIUM",
    "med":        "MEDIUM",
    "moderate":   "MEDIUM",
    "m":          "MEDIUM",
    "low":        "LOW",
    "l":          "LOW",
    "minimal":    "LOW",
    "info":       "LOW",
}

TYPE_ALIASES = {
    "admin_access":       ["admin_access", "admin", "root_access",
                           "administrator", "privileged_access",
                           "admin access"],
    "firewall_rule_open": ["firewall_rule_open", "firewall",
                           "network_exception", "port_open",
                           "firewall_exception", "firewall rule"],
    "encryption_waiver":  ["encryption_waiver", "encryption",
                           "crypto_waiver", "tls_exception",
                           "ssl_exception", "encryption waiver"],
    "data_access":        ["data_access", "data", "database_access",
                           "db_access", "pii_access",
                           "data access"],
    "dev_environment":    ["dev_environment", "dev", "development",
                           "sandbox", "test_environment",
                           "dev environment"],
}

LABELS_COLUMN_ALIASES = {
    "exception_id":   ["exception_id", "id", "exc_id", "record_id"],
    "is_anomaly":     ["is_anomaly", "anomaly", "is_anomalous",
                       "label", "flagged"],
    "anomaly_type":   ["anomaly_type", "anomaly_category",
                       "alert_type", "issue_type"],
    "severity":       ["severity", "risk_level", "priority"],
    "explanation":    ["explanation", "reason", "description",
                       "notes", "detail"],
}

LABELS_REQUIRED_COLUMNS = ["exception_id", "is_anomaly"]
LABELS_OPTIONAL_COLUMNS = ["anomaly_type", "severity", "explanation"]


class DataLoader:
    """Loads CSV data into the GRC SQLite database."""

    def __init__(self, db_manager: DatabaseManager):
        """
        Initialise the data loader.

        Args:
            db_manager: An initialised DatabaseManager instance with tables
                        already created via init_db().
        """
        self.db = db_manager

    def normalize_dataframe(self, df: pd.DataFrame, source_name: str) -> pd.DataFrame:
        """
        Normalize a raw CSV DataFrame to match our standard schema.

        Steps:
        1. Print detected columns
        2. Lowercase all column names, replace spaces with underscores
        3. Map aliases to standard names using COLUMN_ALIASES
        4. Validate all REQUIRED_COLUMNS are present
        5. Add missing OPTIONAL_COLUMNS with None
        6. Normalize status values using STATUS_ALIASES
        7. Normalize risk_level values using RISK_LEVEL_ALIASES
        8. Normalize type values using TYPE_ALIASES
        9. Drop rows where exception_id is null
        10. Deduplicate on exception_id (keep last)
        11. Print normalization summary
        """
        # 1. Setup aliases and required/optional lists based on source_name
        if source_name == "exception_labels":
            aliases_dict = LABELS_COLUMN_ALIASES
            required_cols = LABELS_REQUIRED_COLUMNS
            optional_cols = LABELS_OPTIONAL_COLUMNS
        else:
            aliases_dict = COLUMN_ALIASES
            required_cols = REQUIRED_COLUMNS
            optional_cols = OPTIONAL_COLUMNS

        # 2. Print raw detected columns
        print(f"  === Column Normalization ({source_name}) ===")
        raw_cols = list(df.columns)
        print(f"  Raw columns detected  : {raw_cols}")

        # 3. Clean columns (lowercase, replace spaces with underscores)
        # Match only one raw column per standard column, prioritizing exact matches.
        rename_dict = {}
        mapped_pairs = []
        used_raw_cols = set()

        for std_name, aliases in aliases_dict.items():
            # First, check if there is an exact case-insensitive match for the standard name
            exact_match = None
            for col in df.columns:
                if col.strip().lower().replace(" ", "_") == std_name:
                    exact_match = col
                    break
            
            if exact_match:
                if exact_match != std_name:
                    rename_dict[exact_match] = std_name
                    mapped_pairs.append(f"{exact_match} → {std_name}")
                else:
                    rename_dict[exact_match] = std_name
                used_raw_cols.add(exact_match)
            else:
                # Find the first raw column that matches any of the aliases and is not already used
                matched_col = None
                cleaned_aliases = [a.strip().lower().replace(" ", "_") for a in aliases]
                for col in df.columns:
                    if col in used_raw_cols:
                        continue
                    cleaned_col = col.strip().lower().replace(" ", "_")
                    if cleaned_col in cleaned_aliases:
                        matched_col = col
                        break
                
                if matched_col:
                    rename_dict[matched_col] = std_name
                    mapped_pairs.append(f"{matched_col} → {std_name}")
                    used_raw_cols.add(matched_col)

        df = df.rename(columns=rename_dict)

        # Print columns mapped
        print(f"  Columns mapped        : {', '.join(mapped_pairs) if mapped_pairs else 'None'}")

        # 4. Validate all REQUIRED_COLUMNS are present
        missing_required = [c for c in required_cols if c not in df.columns]
        missing_optional = [c for c in optional_cols if c not in df.columns]
        missing_all = missing_required + missing_optional
        print(f"  Columns not found     : {missing_all}")

        if missing_required:
            raise ValueError(f"CRITICAL ERROR: Required column(s) {missing_required} missing in {source_name} and cannot be mapped.")

        # 5. Add missing OPTIONAL_COLUMNS with None
        for opt_col in missing_optional:
            df[opt_col] = None

        # Rows count before cleaning
        rows_before = len(df)

        # 6. Normalize status values
        unknown_statuses = []
        if "status" in df.columns:
            def normalize_status(val):
                if pd.isna(val):
                    return "PENDING_REVIEW"
                val_str = str(val).strip().lower()
                if val_str in STATUS_ALIASES:
                    return STATUS_ALIASES[val_str]
                else:
                    unknown_statuses.append(str(val))
                    return "PENDING_REVIEW"
            df["status"] = df["status"].apply(normalize_status)

        # 7. Normalize risk_level values
        unknown_risks = []
        if "risk_level" in df.columns:
            def normalize_risk(val):
                if pd.isna(val):
                    return "MEDIUM"
                val_str = str(val).strip().lower()
                if val_str in RISK_LEVEL_ALIASES:
                    return RISK_LEVEL_ALIASES[val_str]
                else:
                    unknown_risks.append(str(val))
                    return "MEDIUM"
            df["risk_level"] = df["risk_level"].apply(normalize_risk)

        # 8. Normalize type values
        unknown_types = []
        if "type" in df.columns:
            type_map = {}
            for std_type, aliases in TYPE_ALIASES.items():
                for alias in aliases:
                    cleaned_alias = alias.strip().lower().replace(" ", "_")
                    if cleaned_alias not in type_map:
                        type_map[cleaned_alias] = std_type
            
            def normalize_type(val):
                if pd.isna(val):
                    return val
                val_str = str(val).strip().lower().replace(" ", "_")
                if val_str in type_map:
                    return type_map[val_str]
                else:
                    unknown_types.append(str(val))
                    return val
            df["type"] = df["type"].apply(normalize_type)

        # Normalize is_anomaly if present
        if "is_anomaly" in df.columns:
            def normalize_bool(val):
                if pd.isna(val):
                    return False
                if isinstance(val, bool):
                    return val
                if isinstance(val, (int, float)):
                    return bool(val)
                val_str = str(val).strip().lower()
                if val_str in ["true", "1", "yes"]:
                    return True
                if val_str in ["false", "0", "no"]:
                    return False
                return False
            df["is_anomaly"] = df["is_anomaly"].apply(normalize_bool)

        # 9. Drop rows where exception_id is null
        df_dropped = df.dropna(subset=["exception_id"])
        df_dropped = df_dropped[df_dropped["exception_id"].astype(str).str.strip() != ""]
        null_dropped = rows_before - len(df_dropped)
        df = df_dropped

        # 10. Deduplicate on exception_id (keep last)
        rows_before_dedup = len(df)
        df = df.drop_duplicates(subset=["exception_id"], keep="last")
        duplicates_removed = rows_before_dedup - len(df)

        # 11. Print normalization summary
        status_str = "N/A"
        if "status" in df.columns:
            status_counts = df["status"].value_counts()
            status_str = ", ".join([f"{k}({v})" for k, v in status_counts.items()])

        risk_col_name = "risk_level" if "risk_level" in df.columns else ("severity" if "severity" in df.columns else None)
        risk_str = "N/A"
        if risk_col_name:
            risk_counts = df[risk_col_name].value_counts()
            risk_str = ", ".join([f"{k}({v})" for k, v in risk_counts.items()])

        print(f"  Rows before cleaning  : {rows_before}")
        print(f"  Null exception_ids    : {null_dropped} dropped")
        print(f"  Duplicates removed    : {duplicates_removed}")
        print(f"  Rows after cleaning   : {len(df)}")
        if "status" in df.columns:
            print(f"  Status values found   : {status_str}")
        if risk_col_name:
            print(f"  Risk values found     : {risk_str}")
        if "status" in df.columns:
            print(f"  Unknown statuses      : {list(set(unknown_statuses))} (mapped to PENDING_REVIEW)")
        if "risk_level" in df.columns or "severity" in df.columns:
            print(f"  Unknown risk levels   : {list(set(unknown_risks))} (mapped to MEDIUM)")
        print("  =============================================")

        if unknown_statuses:
            print(f"  WARNING: Unknown status values found: {list(set(unknown_statuses))}. Mapped to PENDING_REVIEW.")
        if unknown_risks:
            print(f"  WARNING: Unknown risk level values found: {list(set(unknown_risks))}. Mapped to MEDIUM.")
        if unknown_types:
            print(f"  WARNING: Unknown exception types found: {list(set(unknown_types))}. Kept as-is.")

        return df

    def load_registry(self, csv_path: str) -> int:
        """
        Read exception_registry.csv and insert all rows into the exceptions table.

        For each row, computes derived columns before inserting:
          - age_days:       (REFERENCE_DATE - start_date).days
          - days_to_expiry: (end_date - REFERENCE_DATE).days  (negative = expired)
          - is_overdue:     1 if end_date < today AND status == 'ACTIVE', else 0
          - renewal_count:  initialised to 0

        Uses INSERT OR REPLACE to handle safe re-runs.

        Args:
            csv_path: Path to exception_registry.csv

        Returns:
            Number of rows loaded.
        """
        print(f"  Reading {csv_path}...")
        try:
            df = pd.read_csv(csv_path, sep=None, engine='python')
        except FileNotFoundError:
            print(f"  ERROR: {csv_path} not found.")
            print("  Place the official CSV in the data/ folder.")
            return 0
        except Exception as e:
            print(f"  ERROR reading CSV: {e}")
            return 0

        # Normalize columns and values
        df = self.normalize_dataframe(df, "exception_registry")

        from config import get_reference_date
        today = get_reference_date()

        # If DB is empty, today defaults to today's date. Let's try to get it from the CSV data
        # so that our derived calculations during insertion use the correct reference date.
        if today == datetime.date.today() and not df.empty:
            try:
                max_end_val = df["end_date"].max()
                if max_end_val:
                    today = datetime.date.fromisoformat(str(max_end_val)) + datetime.timedelta(days=30)
            except Exception:
                pass

        print(f"  Reference date: {today} (auto-detected from data)")

        conn = self.db.get_connection()
        cursor = conn.cursor()
        loaded = 0

        for _, row in df.iterrows():
            start_date = pd.to_datetime(row["start_date"], dayfirst=True).date()
            end_date = pd.to_datetime(row["end_date"], dayfirst=True).date()

            # Compute derived columns
            age_days = (today - start_date).days
            days_to_expiry = (end_date - today).days
            status = str(row["status"]).strip()
            is_overdue = 1 if (end_date < today and status == "ACTIVE") else 0
            renewal_count = 0

            # Map status to lifecycle current_state
            current_state = STATUS_TO_STATE.get(status, status)

            cursor.execute(
                """
                INSERT OR REPLACE INTO exceptions (
                    exception_id, type, requester, approver, justification,
                    start_date, end_date, status, risk_level, current_state,
                    risk_score, age_days, days_to_expiry, is_overdue,
                    renewal_count, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, datetime('now'))
                """,
                (
                    str(row["exception_id"]),
                    str(row["type"]),
                    str(row["requester"]),
                    str(row["approver"]),
                    str(row["justification"]) if pd.notna(row["justification"]) else None,
                    start_date.isoformat(),
                    end_date.isoformat(),
                    status,
                    str(row["risk_level"]),
                    current_state,
                    0.0,  # risk_score — filled by risk engine in Step 4
                    age_days,
                    days_to_expiry,
                    is_overdue,
                    renewal_count,
                ),
            )
            loaded += 1

        conn.commit()
        return loaded

    def load_labels(self, csv_path: str) -> int:
        """
        Read exception_labels.csv and insert ground truth anomaly labels
        into the risk_scores table, joined with existing exceptions.

        Uses INSERT OR REPLACE for safe re-runs.

        Args:
            csv_path: Path to exception_labels.csv

        Returns:
            Number of label rows loaded.
        """
        print(f"  Reading {csv_path}...")
        try:
            df = pd.read_csv(csv_path, sep=None, engine='python')
        except FileNotFoundError:
            print(f"  ERROR: {csv_path} not found.")
            return 0
        except Exception as e:
            print(f"  ERROR reading CSV: {e}")
            return 0

        # Normalize columns and values
        df = self.normalize_dataframe(df, "exception_labels")

        conn = self.db.get_connection()
        cursor = conn.cursor()
        loaded = 0
        skipped = 0

        for _, row in df.iterrows():
            exception_id = str(row["exception_id"])
            is_anomaly = int(row["is_anomaly"])
            anomaly_type = str(row["anomaly_type"]) if pd.notna(row["anomaly_type"]) and str(row["anomaly_type"]).strip() and str(row["anomaly_type"]) != "None" else None

            # Verify that the exception_id exists in the exceptions table
            cursor.execute(
                "SELECT exception_id FROM exceptions WHERE exception_id = ?",
                (exception_id,),
            )
            if cursor.fetchone() is None:
                skipped += 1
                continue

            # Determine severity: if CSV has a valid severity, use it, else derive it
            csv_severity = row.get("severity")
            if pd.notna(csv_severity) and str(csv_severity).strip() and str(csv_severity) != "None":
                sev_str = str(csv_severity).strip().lower()
                severity = RISK_LEVEL_ALIASES.get(sev_str, "LOW")
            else:
                severity = ANOMALY_SEVERITY.get(anomaly_type, "LOW") if anomaly_type else "LOW"

            # Insert or replace into risk_scores
            cursor.execute(
                """
                INSERT OR REPLACE INTO risk_scores (
                    exception_id, base_score, duration_multiplier,
                    accumulation_bonus, final_score, anomaly_type,
                    predicted_anomaly, severity, scored_at
                ) VALUES (?, 0.0, 1.0, 0.0, 0.0, ?, ?, ?, datetime('now'))
                """,
                (
                    exception_id,
                    anomaly_type,
                    is_anomaly,
                    severity,
                ),
            )
            loaded += 1

        if skipped > 0:
            print(f"  WARNING: {skipped} label(s) skipped — exception_id not found in exceptions table.")

        conn.commit()
        return loaded

    def run_all(self, registry_path: str, labels_path: str):
        """
        Run the full data loading pipeline: registry first, then labels.

        Prints a formatted summary showing record counts, status breakdown,
        risk level breakdown, and overdue count.

        Args:
            registry_path: Path to exception_registry.csv
            labels_path:   Path to exception_labels.csv
        """
        # Load registry
        num_exceptions = self.load_registry(registry_path)

        # Load labels
        num_labels = self.load_labels(labels_path)

        # Query for summary stats
        conn = self.db.get_connection()
        cursor = conn.cursor()

        # Anomalous count
        cursor.execute("SELECT COUNT(*) FROM risk_scores WHERE predicted_anomaly = 1")
        num_anomalous = cursor.fetchone()[0]
        anomaly_pct = (num_anomalous / num_exceptions * 100) if num_exceptions > 0 else 0.0

        # Status breakdown
        cursor.execute("SELECT status, COUNT(*) as cnt FROM exceptions GROUP BY status ORDER BY cnt DESC")
        status_rows = cursor.fetchall()

        # Risk level breakdown
        cursor.execute("SELECT risk_level, COUNT(*) as cnt FROM exceptions GROUP BY risk_level ORDER BY cnt DESC")
        risk_rows = cursor.fetchall()

        # Overdue count
        cursor.execute("SELECT COUNT(*) FROM exceptions WHERE is_overdue = 1")
        num_overdue = cursor.fetchone()[0]

        # Print summary
        print()
        print("  === Data Loading Summary ===")
        print(f"  Exceptions loaded    : {num_exceptions}")
        print(f"  Labels joined        : {num_labels}")
        print(f"  Anomalous records    : {num_anomalous}  ({anomaly_pct:.1f}%)")
        print()
        print("  Status breakdown:")
        for row in status_rows:
            print(f"    {row[0]:25s}: {row[1]:>4d}")
        print()
        print("  Risk level breakdown:")
        for row in risk_rows:
            print(f"    {row[0]:25s}: {row[1]:>4d}")
        print()
        print(f"  Overdue (expired but still Active) : {num_overdue}")
        print("  ===========================")
        print()

    def verify_load(self):
        """
        Run 4 sanity-check SQL queries and print the results.

        Queries:
          1. Total exceptions count
          2. Total risk_scores count
          3. Status breakdown (GROUP BY status)
          4. Overdue exceptions count (is_overdue = 1)
        """
        conn = self.db.get_connection()
        cursor = conn.cursor()

        print()
        print("  --- Verification Checks ---")

        # Check 1: Total exceptions
        cursor.execute("SELECT COUNT(*) FROM exceptions")
        total_exceptions = cursor.fetchone()[0]
        print(f"  1. Total exceptions       : {total_exceptions}")

        # Check 2: Total risk_scores
        cursor.execute("SELECT COUNT(*) FROM risk_scores")
        total_risk_scores = cursor.fetchone()[0]
        print(f"  2. Total risk_scores      : {total_risk_scores}")

        # Check 3: Status breakdown
        cursor.execute("SELECT status, COUNT(*) as cnt FROM exceptions GROUP BY status ORDER BY cnt DESC")
        status_rows = cursor.fetchall()
        print("  3. Status breakdown       :")
        for row in status_rows:
            print(f"       {row[0]:25s}: {row[1]:>4d}")

        # Check 4: Overdue count
        cursor.execute("SELECT COUNT(*) FROM exceptions WHERE is_overdue = 1")
        num_overdue = cursor.fetchone()[0]
        print(f"  4. Overdue exceptions     : {num_overdue}")

        print("  ---------------------------")
        print()


# ── Standalone usage ─────────────────────────────────────────────────────────
if __name__ == "__main__":
    sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
    import config

    db = DatabaseManager()
    db.init_db()

    loader = DataLoader(db)
    loader.run_all(
        registry_path=os.path.join(config.DATA_DIR, "exception_registry.csv"),
        labels_path=os.path.join(config.DATA_DIR, "exception_labels.csv"),
    )
    loader.verify_load()
    db.close()
