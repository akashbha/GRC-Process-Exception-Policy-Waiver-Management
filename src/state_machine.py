"""
state_machine.py — Lifecycle state machine and anomaly detection for the
GRC Exception & Policy Waiver system.

Contains three core classes:
  - ExceptionStateMachine: manages state transitions for a single exception
  - AnomalyDetector:       rule-based detection of the 5 PS1 anomaly types
  - LifecycleManager:      batch operations across all exceptions

All date comparisons use the fixed reference date 2026-06-20 for
reproducible results.

Usage:
    from src.database import DatabaseManager
    from src.state_machine import AnomalyDetector, LifecycleManager
    db = DatabaseManager()
    detector = AnomalyDetector(db)
    summary = detector.detect_and_save()
"""

import csv
import datetime
import os
import sqlite3
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import config
from src.database import DatabaseManager


# =============================================================================
# SECTION 1 — State and transition definitions
# =============================================================================

STATES = [
    "REQUESTED",
    "REVIEWED",
    "APPROVED",
    "ACTIVE",
    "RENEWAL_REQUESTED",
    "RE_APPROVED",
    "REVOKED",
    "EXPIRED",
]

# Each state maps to the set of states it is allowed to transition INTO
VALID_TRANSITIONS = {
    "REQUESTED":          {"REVIEWED", "REVOKED"},
    "REVIEWED":           {"APPROVED", "REVOKED"},
    "APPROVED":           {"ACTIVE", "REVOKED"},
    "ACTIVE":             {"RENEWAL_REQUESTED", "REVOKED", "EXPIRED"},
    "RENEWAL_REQUESTED":  {"RE_APPROVED", "REVOKED", "EXPIRED"},
    "RE_APPROVED":        {"ACTIVE", "REVOKED"},
    "REVOKED":            set(),   # terminal state
    "EXPIRED":            set(),   # terminal state
}

# States that mean the exception is still live and being monitored
ACTIVE_STATES = {"ACTIVE", "RENEWAL_REQUESTED", "RE_APPROVED"}

# States where the exception is permanently closed
TERMINAL_STATES = {"REVOKED", "EXPIRED"}

# Fixed reference date for reproducible results
from config import get_reference_date
REFERENCE_DATE = get_reference_date()


# =============================================================================
# SECTION 2 — ExceptionStateMachine class
# =============================================================================

class ExceptionStateMachine:
    """
    Manages lifecycle state transitions for a single policy exception.

    Validates every transition against the VALID_TRANSITIONS map, logs
    events to the lifecycle_events table, writes to the audit_log, and
    detects anomalous states based on the PS1 anomaly definitions.
    """

    def __init__(self, db_manager: DatabaseManager, exception_id: str):
        """
        Load the exception from the database and set self.current_state.

        Args:
            db_manager:   An initialised DatabaseManager instance.
            exception_id: The unique ID of the exception (e.g. 'EXC-0001').

        Raises:
            ValueError: If the exception_id is not found in the database.
        """
        self.db = db_manager
        self.exception_id = exception_id

        try:
            conn = self.db.get_connection()
            cursor = conn.cursor()
            cursor.execute(
                "SELECT current_state, end_date FROM exceptions WHERE exception_id = ?",
                (exception_id,),
            )
            row = cursor.fetchone()
            if row is None:
                raise ValueError(
                    f"Exception '{exception_id}' not found in database."
                )
            self.current_state = row["current_state"]
            self._end_date_str = row["end_date"]
        except sqlite3.Error as e:
            raise RuntimeError(
                f"Database error loading exception '{exception_id}': {e}"
            ) from e

    def get_current_state(self) -> str:
        """Return the current lifecycle state of this exception from the DB."""
        try:
            conn = self.db.get_connection()
            cursor = conn.cursor()
            cursor.execute(
                "SELECT current_state FROM exceptions WHERE exception_id = ?",
                (self.exception_id,),
            )
            row = cursor.fetchone()
            if row is None:
                raise ValueError(
                    f"Exception '{self.exception_id}' not found in database."
                )
            self.current_state = row["current_state"]
            return self.current_state
        except sqlite3.Error as e:
            raise RuntimeError(
                f"Database error reading state for '{self.exception_id}': {e}"
            ) from e

    def can_transition(self, to_state: str) -> bool:
        """
        Check whether a transition from the current state to to_state is valid.

        Args:
            to_state: The target state to transition to.

        Returns:
            True if the transition is allowed by VALID_TRANSITIONS, False otherwise.
        """
        allowed = VALID_TRANSITIONS.get(self.current_state, set())
        return to_state in allowed

    def transition(self, to_state: str, performed_by: str = "system",
                   notes: str = None) -> dict:
        """
        Attempt a state transition for this exception.

        Steps:
          1. Validate against VALID_TRANSITIONS
          2. Update exceptions.current_state and updated_at
          3. If terminal state, also update exceptions.status
          4. Insert into lifecycle_events
          5. Insert into audit_log
          6. Update self.current_state

        Args:
            to_state:     Target lifecycle state.
            performed_by: Username or system identifier making the change.
            notes:        Optional notes for the lifecycle event.

        Returns:
            Dict with keys: success (bool), from/to (str), or error (str).
        """
        from_state = self.current_state

        # Validate the transition
        if not self.can_transition(to_state):
            return {
                "success": False,
                "error": f"Invalid transition from {from_state} to {to_state}",
            }

        try:
            conn = self.db.get_connection()
            cursor = conn.cursor()

            # Update current_state and updated_at
            cursor.execute(
                """
                UPDATE exceptions
                SET current_state = ?, updated_at = datetime('now')
                WHERE exception_id = ?
                """,
                (to_state, self.exception_id),
            )

            # If moving to a terminal state, also update the status column
            if to_state == "EXPIRED":
                cursor.execute(
                    "UPDATE exceptions SET status = ? WHERE exception_id = ?",
                    ("EXPIRED", self.exception_id),
                )
            elif to_state == "REVOKED":
                cursor.execute(
                    "UPDATE exceptions SET status = ? WHERE exception_id = ?",
                    ("REVOKED", self.exception_id),
                )

            # Insert lifecycle event
            cursor.execute(
                """
                INSERT INTO lifecycle_events
                    (exception_id, from_state, to_state, event_type,
                     performed_by, notes)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    self.exception_id,
                    from_state,
                    to_state,
                    "STATE_TRANSITION",
                    performed_by,
                    notes,
                ),
            )

            # Insert audit log entry
            details = f"{from_state} -> {to_state}"
            cursor.execute(
                """
                INSERT INTO audit_log
                    (exception_id, action, performed_by, details)
                VALUES (?, ?, ?, ?)
                """,
                (self.exception_id, "STATE_CHANGE", performed_by, details),
            )

            conn.commit()

            # Update local state
            self.current_state = to_state

            return {"success": True, "from": from_state, "to": to_state}

        except sqlite3.Error as e:
            return {
                "success": False,
                "error": f"Database error during transition: {e}",
            }

    def request_renewal(self, performed_by: str = "system") -> dict:
        """
        Shortcut: transition ACTIVE -> RENEWAL_REQUESTED.

        Also increments exceptions.renewal_count by 1 in the database.

        Args:
            performed_by: Username or system identifier making the request.

        Returns:
            Transition result dict.
        """
        result = self.transition(
            "RENEWAL_REQUESTED",
            performed_by=performed_by,
            notes="Renewal requested",
        )
        if result["success"]:
            try:
                conn = self.db.get_connection()
                cursor = conn.cursor()
                cursor.execute(
                    """
                    UPDATE exceptions
                    SET renewal_count = renewal_count + 1
                    WHERE exception_id = ?
                    """,
                    (self.exception_id,),
                )
                conn.commit()
            except sqlite3.Error as e:
                return {
                    "success": False,
                    "error": f"Failed to increment renewal_count: {e}",
                }
        return result

    def approve_renewal(self, performed_by: str = "system") -> dict:
        """
        Shortcut: transition RENEWAL_REQUESTED -> RE_APPROVED -> ACTIVE.

        Performs two sequential transitions. If the first fails, the second
        is not attempted.

        Args:
            performed_by: Username or system identifier approving the renewal.

        Returns:
            Final transition result dict (RE_APPROVED -> ACTIVE).
        """
        # First: RENEWAL_REQUESTED -> RE_APPROVED
        result = self.transition(
            "RE_APPROVED",
            performed_by=performed_by,
            notes="Renewal approved",
        )
        if not result["success"]:
            return result

        # Second: RE_APPROVED -> ACTIVE
        result = self.transition(
            "ACTIVE",
            performed_by=performed_by,
            notes="Re-activated after renewal approval",
        )
        return result

    def revoke(self, performed_by: str = "system",
               reason: str = None) -> dict:
        """
        Shortcut: transition current_state -> REVOKED from any valid state.

        REVOKED is reachable from every non-terminal state.

        Args:
            performed_by: Username or system identifier revoking the exception.
            reason:       Optional reason for revocation.

        Returns:
            Transition result dict.
        """
        return self.transition(
            "REVOKED",
            performed_by=performed_by,
            notes=reason,
        )

    def expire(self, performed_by: str = "system") -> dict:
        """
        Shortcut: transition ACTIVE or RENEWAL_REQUESTED -> EXPIRED.

        Only valid if end_date < reference date (2026-06-20). If the end
        date has not yet passed, returns an error instead of transitioning.

        Args:
            performed_by: Username or system identifier expiring the exception.

        Returns:
            Transition result dict.
        """
        # Check that end_date has actually passed
        end_date = datetime.date.fromisoformat(self._end_date_str)
        if end_date >= REFERENCE_DATE:
            return {
                "success": False,
                "error": "Cannot expire: end_date not yet passed",
            }

        return self.transition(
            "EXPIRED",
            performed_by=performed_by,
            notes=f"Auto-expired: end_date {self._end_date_str} has passed",
        )

    def get_history(self) -> list:
        """
        Return all lifecycle events for this exception, ordered chronologically.

        Returns:
            List of dicts, each with keys: id, from_state, to_state,
            event_type, performed_by, notes, created_at.
        """
        try:
            conn = self.db.get_connection()
            cursor = conn.cursor()
            cursor.execute(
                """
                SELECT id, from_state, to_state, event_type,
                       performed_by, notes, created_at
                FROM lifecycle_events
                WHERE exception_id = ?
                ORDER BY created_at ASC
                """,
                (self.exception_id,),
            )
            rows = cursor.fetchall()
            return [
                {
                    "id": row["id"],
                    "from_state": row["from_state"],
                    "to_state": row["to_state"],
                    "event_type": row["event_type"],
                    "performed_by": row["performed_by"],
                    "notes": row["notes"],
                    "created_at": row["created_at"],
                }
                for row in rows
            ]
        except sqlite3.Error as e:
            raise RuntimeError(
                f"Database error reading history for '{self.exception_id}': {e}"
            ) from e


# =============================================================================
# SECTION 3 — AnomalyDetector class
# =============================================================================

class AnomalyDetector:
    """
    Scans ALL exceptions in the database and detects the 5 anomaly types
    defined in the PS1 problem statement ground truth labels.

    This is NOT ML — it is deterministic rule-based detection. The rules
    exactly match the logic used to create exception_labels.csv, applied
    in priority order so each exception gets at most one anomaly type.
    """

    @property
    def reference_date(self):
        from config import get_reference_date
        return get_reference_date()

    def __init__(self, db_manager: DatabaseManager):
        """
        Initialise the anomaly detector.

        Args:
            db_manager: An initialised DatabaseManager instance.
        """
        self.db = db_manager

    def detect_all(self) -> list:
        """
        Scan every exception and return a list of detected anomalies.

        Applies 5 rules in priority order — only the HIGHEST priority
        anomaly is assigned per exception (no double-flagging):

          P1: EXPIRED_ACTIVE_EXCEPTION  (severity CRITICAL)
          P2: CRITICAL_RISK_EXCEPTION   (severity HIGH)
          P3: LONG_RUNNING_EXCEPTION    (severity HIGH)
          P4: HIGH_RISK_LONG_EXCEPTION  (severity MEDIUM)
          P5: STALLED_REVIEW            (severity MEDIUM)

        Returns:
            List of dicts, one per anomaly found. Each dict contains:
            exception_id, anomaly_type, severity, message, requester,
            approver, risk_level, start_date, end_date, status, age_days.
        """
        try:
            conn = self.db.get_connection()
            cursor = conn.cursor()

            cursor.execute("""
                SELECT exception_id, type, requester, approver, risk_level,
                       status, start_date, end_date, age_days, days_to_expiry
                FROM exceptions
            """)
            rows = cursor.fetchall()
        except sqlite3.Error as e:
            raise RuntimeError(f"Database error scanning exceptions: {e}") from e

        anomalies = []

        for row in rows:
            eid = row["exception_id"]
            status = row["status"]
            risk_level = row["risk_level"]
            start_date_str = row["start_date"]
            end_date_str = row["end_date"]
            age_days = row["age_days"]

            start_date = datetime.date.fromisoformat(start_date_str)
            end_date = datetime.date.fromisoformat(end_date_str)
            duration = (end_date - start_date).days

            # Base dict for all anomalies from this exception
            base = {
                "exception_id": eid,
                "requester": row["requester"],
                "approver": row["approver"],
                "risk_level": risk_level,
                "start_date": start_date_str,
                "end_date": end_date_str,
                "status": status,
                "age_days": age_days,
            }

            # ── PRIORITY 1: EXPIRED_ACTIVE_EXCEPTION ─────────────────────
            if status == "ACTIVE" and end_date < self.reference_date:
                anomalies.append({
                    **base,
                    "anomaly_type": "EXPIRED_ACTIVE_EXCEPTION",
                    "severity": "CRITICAL",
                    "message": (
                        f"{eid}: Exception expired on {end_date_str} but "
                        f"still marked ACTIVE. Immediate revocation required."
                    ),
                })
                continue

            # ── PRIORITY 2: CRITICAL_RISK_EXCEPTION ──────────────────────
            if risk_level == "CRITICAL" and status == "ACTIVE":
                anomalies.append({
                    **base,
                    "anomaly_type": "CRITICAL_RISK_EXCEPTION",
                    "severity": "HIGH",
                    "message": (
                        f"{eid}: CRITICAL risk exception has been ACTIVE "
                        f"since {start_date_str}. Mandatory re-review overdue."
                    ),
                })
                continue

            # ── PRIORITY 3: LONG_RUNNING_EXCEPTION ───────────────────────
            if duration > 180 and status in ("ACTIVE", "EXPIRED"):
                anomalies.append({
                    **base,
                    "anomaly_type": "LONG_RUNNING_EXCEPTION",
                    "severity": "HIGH",
                    "message": (
                        f"{eid}: Exception ran for {duration} days (>180) "
                        f"without renewal. Exceeds maximum allowed duration."
                    ),
                })
                continue

            # ── PRIORITY 4: HIGH_RISK_LONG_EXCEPTION ─────────────────────
            if (risk_level == "HIGH"
                    and (self.reference_date - start_date).days > 90
                    and status == "ACTIVE"):
                active_days = (self.reference_date - start_date).days
                anomalies.append({
                    **base,
                    "anomaly_type": "HIGH_RISK_LONG_EXCEPTION",
                    "severity": "MEDIUM",
                    "message": (
                        f"{eid}: HIGH risk exception active for "
                        f"{active_days} days without review."
                    ),
                })
                continue

            # ── PRIORITY 5: STALLED_REVIEW ───────────────────────────────
            if (status in ("REVIEWED", "PENDING_REVIEW")
                    and (self.reference_date - start_date).days > 30):
                stalled_days = (self.reference_date - start_date).days
                anomalies.append({
                    **base,
                    "anomaly_type": "STALLED_REVIEW",
                    "severity": "MEDIUM",
                    "message": (
                        f"{eid}: Exception has been pending review for "
                        f"{stalled_days} days. Escalation required."
                    ),
                })
                continue

        return anomalies

    def detect_and_save(self) -> dict:
        """
        Run detect_all(), then persist results to alerts and risk_scores tables.

        Steps:
          1. Clear previous rule-based alerts (for idempotent re-runs)
          2. Reset all risk_scores predicted_anomaly to 0
          3. Run detect_all()
          4. INSERT each anomaly into the alerts table
          5. UPDATE risk_scores with detected anomaly info
          6. Print and return a detection summary

        Returns:
            Dict with keys: total_scanned, anomalies_detected,
            by_type (dict), by_severity (dict).
        """
        try:
            conn = self.db.get_connection()
            cursor = conn.cursor()

            # Count total exceptions before detection
            cursor.execute("SELECT COUNT(*) FROM exceptions")
            total_scanned = cursor.fetchone()[0]

            # Clear previous detection results for idempotent re-runs
            cursor.execute("DELETE FROM alerts")
            cursor.execute("""
                UPDATE risk_scores
                SET predicted_anomaly = 0,
                    anomaly_type = NULL,
                    severity = NULL
            """)
            conn.commit()

            # Run rule-based detection
            anomalies = self.detect_all()

            # Save results
            for anomaly in anomalies:
                # Insert alert
                cursor.execute(
                    """
                    INSERT INTO alerts
                        (exception_id, alert_type, severity, message, is_resolved)
                    VALUES (?, ?, ?, ?, 0)
                    """,
                    (
                        anomaly["exception_id"],
                        anomaly["anomaly_type"],
                        anomaly["severity"],
                        anomaly["message"],
                    ),
                )

                # Update risk_scores
                cursor.execute(
                    """
                    UPDATE risk_scores
                    SET anomaly_type = ?,
                        predicted_anomaly = 1,
                        severity = ?
                    WHERE exception_id = ?
                    """,
                    (
                        anomaly["anomaly_type"],
                        anomaly["severity"],
                        anomaly["exception_id"],
                    ),
                )

            conn.commit()

        except sqlite3.Error as e:
            raise RuntimeError(f"Database error during anomaly detection: {e}") from e

        # Compute summary statistics
        by_type = {}
        by_severity = {}
        for a in anomalies:
            by_type[a["anomaly_type"]] = by_type.get(a["anomaly_type"], 0) + 1
            by_severity[a["severity"]] = by_severity.get(a["severity"], 0) + 1

        # Print summary
        print()
        print("  === Anomaly Detection Summary ===")
        print(f"  Total exceptions scanned : {total_scanned}")
        print(f"  Anomalies detected       : {len(anomalies)}")
        print()
        print("  By type:")
        for atype in [
            "EXPIRED_ACTIVE_EXCEPTION",
            "CRITICAL_RISK_EXCEPTION",
            "LONG_RUNNING_EXCEPTION",
            "HIGH_RISK_LONG_EXCEPTION",
            "STALLED_REVIEW",
        ]:
            count = by_type.get(atype, 0)
            if count > 0:
                print(f"    {atype:30s}: {count:>4d}")
        print()
        print("  By severity:")
        for sev in ["CRITICAL", "HIGH", "MEDIUM", "LOW"]:
            count = by_severity.get(sev, 0)
            if count > 0:
                print(f"    {sev:30s}: {count:>4d}")
        print("  =================================")
        print()

        return {
            "total_scanned": total_scanned,
            "anomalies_detected": len(anomalies),
            "by_type": by_type,
            "by_severity": by_severity,
        }

    def evaluate_against_labels(self) -> dict:
        """
        Compare rule-based predictions against ground truth anomaly labels.

        Reads ground truth from data/exception_labels.csv (preserving the
        original labels independently of any DB updates). Compares against
        risk_scores.predicted_anomaly set by detect_and_save().

        Prints a sklearn classification report and critical exception catch
        rate. Returns a dict with precision, recall, f1, critical_catch_rate.

        Returns:
            Dict with keys: precision, recall, f1, critical_catch_rate.
        """
        # Import sklearn here to keep top-level imports minimal
        from sklearn.metrics import classification_report, precision_recall_fscore_support

        # Read ground truth from CSV
        labels_path = os.path.join(config.DATA_DIR, "exception_labels.csv")
        ground_truth = {}
        try:
            with open(labels_path, "r", encoding="utf-8") as f:
                reader = csv.DictReader(f)
                for row in reader:
                    ground_truth[row["exception_id"]] = {
                        "is_anomaly": int(row["is_anomaly"]),
                        "anomaly_type": row.get("anomaly_type", "").strip() or None,
                    }
        except FileNotFoundError:
            raise FileNotFoundError(
                f"Ground truth labels not found at '{labels_path}'. "
                f"Cannot evaluate without labels."
            )

        # Read predictions from risk_scores
        try:
            conn = self.db.get_connection()
            cursor = conn.cursor()
            cursor.execute("""
                SELECT r.exception_id, r.predicted_anomaly, e.risk_level
                FROM risk_scores r
                JOIN exceptions e ON r.exception_id = e.exception_id
            """)
            pred_rows = cursor.fetchall()
        except sqlite3.Error as e:
            raise RuntimeError(f"Database error reading predictions: {e}") from e

        predictions = {
            row["exception_id"]: {
                "predicted": row["predicted_anomaly"],
                "risk_level": row["risk_level"],
            }
            for row in pred_rows
        }

        # Build aligned y_true and y_pred arrays
        y_true = []
        y_pred = []
        critical_total = 0
        critical_caught = 0

        for eid in sorted(ground_truth.keys()):
            gt = ground_truth[eid]["is_anomaly"]
            pred = predictions.get(eid, {}).get("predicted", 0)
            risk_level = predictions.get(eid, {}).get("risk_level", "")

            y_true.append(gt)
            y_pred.append(pred)

            # Track critical exception catch rate
            # Critical = CRITICAL risk_level AND actually anomalous in ground truth
            if risk_level == "CRITICAL" and gt == 1:
                critical_total += 1
                if pred == 1:
                    critical_caught += 1

        # Print classification report
        print()
        report = classification_report(
            y_true, y_pred,
            target_names=["Compliant", "At-Risk Exception"],
        )
        print(report)

        # Critical catch rate
        critical_catch_rate = (
            critical_caught / critical_total if critical_total > 0 else 0.0
        )
        print(
            f"  Critical exception catch rate: "
            f"{critical_caught}/{critical_total} "
            f"({critical_catch_rate:.1%})"
        )

        # Extract precision, recall, f1 for the positive class (At-Risk)
        precision, recall, f1, _ = precision_recall_fscore_support(
            y_true, y_pred, average="binary", pos_label=1,
        )

        return {
            "precision": float(precision),
            "recall": float(recall),
            "f1": float(f1),
            "critical_catch_rate": float(critical_catch_rate),
        }


# =============================================================================
# SECTION 4 — LifecycleManager class
# =============================================================================

class LifecycleManager:
    """
    Batch operations across all exceptions.

    Used by the alert system and daily scheduler to expire overdue
    exceptions, find soon-to-expire items, and generate portfolio
    summaries for the dashboard.
    """

    @property
    def reference_date(self):
        from config import get_reference_date
        return get_reference_date()

    def __init__(self, db_manager: DatabaseManager):
        """
        Initialise the lifecycle manager.

        Args:
            db_manager: An initialised DatabaseManager instance.
        """
        self.db = db_manager

    def expire_overdue_exceptions(self) -> int:
        """
        Find all ACTIVE exceptions whose end_date has passed and expire them.

        For each overdue exception, creates an ExceptionStateMachine and
        calls expire(). Skips any that fail (e.g. already terminal).

        Returns:
            Count of exceptions successfully expired.
        """
        try:
            conn = self.db.get_connection()
            cursor = conn.cursor()
            ref_str = self.reference_date.isoformat()

            cursor.execute(
                """
                SELECT exception_id FROM exceptions
                WHERE status = 'ACTIVE' AND end_date < ?
                """,
                (ref_str,),
            )
            overdue_ids = [row["exception_id"] for row in cursor.fetchall()]
        except sqlite3.Error as e:
            raise RuntimeError(f"Database error finding overdue exceptions: {e}") from e

        expired_count = 0
        for eid in overdue_ids:
            try:
                sm = ExceptionStateMachine(self.db, eid)
                result = sm.expire(performed_by="system_scheduler")
                if result["success"]:
                    expired_count += 1
            except (ValueError, RuntimeError):
                # Skip exceptions that can't be expired (e.g. already terminal)
                continue

        return expired_count

    def get_expiring_soon(self, days: int = 7) -> list:
        """
        Return exceptions expiring within the given number of days.

        Finds ACTIVE exceptions whose end_date falls between REFERENCE_DATE
        and REFERENCE_DATE + days (inclusive).

        Args:
            days: Number of days to look ahead (default 7).

        Returns:
            List of dicts with keys: exception_id, type, requester,
            approver, end_date, risk_level, days_to_expiry.
            Ordered by end_date ASC (most urgent first).
        """
        try:
            conn = self.db.get_connection()
            cursor = conn.cursor()
            ref_str = self.reference_date.isoformat()
            future_str = (self.reference_date + datetime.timedelta(days=days)).isoformat()

            cursor.execute(
                """
                SELECT exception_id, type, requester, approver,
                       end_date, risk_level, days_to_expiry
                FROM exceptions
                WHERE status = 'ACTIVE'
                  AND end_date >= ?
                  AND end_date <= ?
                ORDER BY end_date ASC
                """,
                (ref_str, future_str),
            )
            rows = cursor.fetchall()
            return [
                {
                    "exception_id": row["exception_id"],
                    "type": row["type"],
                    "requester": row["requester"],
                    "approver": row["approver"],
                    "end_date": row["end_date"],
                    "risk_level": row["risk_level"],
                    "days_to_expiry": row["days_to_expiry"],
                }
                for row in rows
            ]
        except sqlite3.Error as e:
            raise RuntimeError(f"Database error finding expiring exceptions: {e}") from e

    def get_stalled_reviews(self, threshold_days: int = 30) -> list:
        """
        Return exceptions stuck in review state beyond the threshold.

        Finds exceptions with status REVIEWED or PENDING_REVIEW where
        (REFERENCE_DATE - start_date).days exceeds threshold_days.

        Args:
            threshold_days: Minimum days stalled to qualify (default 30).

        Returns:
            List of dicts with keys: exception_id, type, requester,
            approver, start_date, days_stalled, risk_level.
            Ordered by days_stalled DESC (longest stalled first).
        """
        try:
            conn = self.db.get_connection()
            cursor = conn.cursor()

            cursor.execute("""
                SELECT exception_id, type, requester, approver,
                       start_date, risk_level, age_days
                FROM exceptions
                WHERE status IN ('REVIEWED', 'PENDING_REVIEW')
                ORDER BY age_days DESC
            """)
            rows = cursor.fetchall()

            results = []
            for row in rows:
                start_date = datetime.date.fromisoformat(row["start_date"])
                days_stalled = (self.reference_date - start_date).days
                if days_stalled > threshold_days:
                    results.append({
                        "exception_id": row["exception_id"],
                        "type": row["type"],
                        "requester": row["requester"],
                        "approver": row["approver"],
                        "start_date": row["start_date"],
                        "days_stalled": days_stalled,
                        "risk_level": row["risk_level"],
                    })

            return results

        except sqlite3.Error as e:
            raise RuntimeError(f"Database error finding stalled reviews: {e}") from e

    def get_portfolio_summary(self) -> dict:
        """
        Return a comprehensive portfolio summary for the dashboard.

        Queries the database for counts by status, risk level, type, and
        department (using approver as proxy). Also computes renewal rate
        and monthly exception creation trend.

        Returns:
            Dict with keys: total_active, total_expired, total_revoked,
            expiring_in_7_days, overdue_not_revoked, critical_risk_active,
            by_type, by_department, renewal_rate, exception_creep.
        """
        try:
            conn = self.db.get_connection()
            cursor = conn.cursor()
            ref_str = self.reference_date.isoformat()
            week_str = (self.reference_date + datetime.timedelta(days=7)).isoformat()

            # Total active
            cursor.execute(
                "SELECT COUNT(*) FROM exceptions WHERE status = ?", ("ACTIVE",)
            )
            total_active = cursor.fetchone()[0]

            # Total expired
            cursor.execute(
                "SELECT COUNT(*) FROM exceptions WHERE status = ?", ("EXPIRED",)
            )
            total_expired = cursor.fetchone()[0]

            # Total revoked
            cursor.execute(
                "SELECT COUNT(*) FROM exceptions WHERE status = ?", ("REVOKED",)
            )
            total_revoked = cursor.fetchone()[0]

            # Expiring in 7 days
            cursor.execute(
                """
                SELECT COUNT(*) FROM exceptions
                WHERE status = 'ACTIVE' AND end_date >= ? AND end_date <= ?
                """,
                (ref_str, week_str),
            )
            expiring_in_7_days = cursor.fetchone()[0]

            # Overdue not revoked (expired end_date but still ACTIVE)
            cursor.execute(
                "SELECT COUNT(*) FROM exceptions WHERE is_overdue = 1"
            )
            overdue_not_revoked = cursor.fetchone()[0]

            # Critical risk active
            cursor.execute(
                """
                SELECT COUNT(*) FROM exceptions
                WHERE risk_level = 'CRITICAL' AND status = 'ACTIVE'
                """
            )
            critical_risk_active = cursor.fetchone()[0]

            # By exception type
            cursor.execute(
                "SELECT type, COUNT(*) as cnt FROM exceptions GROUP BY type"
            )
            by_type = {row["type"]: row["cnt"] for row in cursor.fetchall()}

            # By department (approver as proxy)
            cursor.execute(
                "SELECT approver, COUNT(*) as cnt FROM exceptions GROUP BY approver"
            )
            by_department = {
                row["approver"]: row["cnt"] for row in cursor.fetchall()
            }

            # Renewal rate: renewed / (renewed + revoked)
            cursor.execute(
                """
                SELECT COUNT(*) FROM exceptions
                WHERE status IN ('RENEWAL_REQUESTED', 'RE_APPROVED')
                   OR renewal_count > 0
                """
            )
            renewed = cursor.fetchone()[0]
            renewal_rate = (
                renewed / (renewed + total_revoked)
                if (renewed + total_revoked) > 0
                else 0.0
            )

            # Exception creep: count per month based on start_date
            cursor.execute(
                """
                SELECT substr(start_date, 1, 7) as month, COUNT(*) as cnt
                FROM exceptions
                GROUP BY substr(start_date, 1, 7)
                ORDER BY month ASC
                """
            )
            exception_creep = [
                {"month": row["month"], "count": row["cnt"]}
                for row in cursor.fetchall()
            ]

            return {
                "total_active": total_active,
                "total_expired": total_expired,
                "total_revoked": total_revoked,
                "expiring_in_7_days": expiring_in_7_days,
                "overdue_not_revoked": overdue_not_revoked,
                "critical_risk_active": critical_risk_active,
                "by_type": by_type,
                "by_department": by_department,
                "renewal_rate": round(renewal_rate, 4),
                "exception_creep": exception_creep,
            }

        except sqlite3.Error as e:
            raise RuntimeError(
                f"Database error generating portfolio summary: {e}"
            ) from e
