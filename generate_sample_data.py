"""
Generate synthetic sample data for the GRC Exception Manager.
Creates:
  - data/exception_registry.csv  (600 records)
  - data/exception_labels.csv    (600 records with ground truth anomaly labels)
"""

import random
import csv
import os
from datetime import datetime, timedelta

random.seed(42)

# ── Constants (mirror config.py) ──────────────────────────────────────────────
EXCEPTION_TYPES = [
    "admin_access",
    "firewall_rule_open",
    "encryption_waiver",
    "data_access",
    "dev_environment",
]

RISK_LEVELS = ["LOW", "MEDIUM", "HIGH", "CRITICAL"]

LIFECYCLE_STATES = [
    "REQUESTED",
    "REVIEWED",
    "APPROVED",
    "ACTIVE",
    "RENEWAL_REQUESTED",
    "RE_APPROVED",
    "REVOKED",
    "EXPIRED",
]

ANOMALY_TYPES = [
    "EXPIRED_ACTIVE_EXCEPTION",
    "CRITICAL_RISK_EXCEPTION",
    "LONG_RUNNING_EXCEPTION",
    "HIGH_RISK_LONG_EXCEPTION",
    "STALLED_REVIEW",
]

DEPARTMENTS = [
    "IT Security", "Cloud Infrastructure", "Data Engineering",
    "DevOps", "Network Operations", "Application Development",
    "Identity & Access Management", "Risk Management",
    "Compliance", "Internal Audit",
]

OWNERS = [
    "alice.martin", "bob.chen", "carol.singh", "david.mueller",
    "emma.johnson", "frank.williams", "grace.lee", "henry.patel",
    "irene.garcia", "james.taylor", "karen.brown", "liam.wilson",
    "maria.lopez", "nathan.kim", "olivia.thomas", "peter.anderson",
    "quinn.davis", "rachel.clark", "samuel.moore", "tina.jackson",
]

APPROVERS = [
    "vp.security", "ciso.office", "dir.compliance", "head.risk",
    "mgr.infrastructure", "dir.engineering", "head.audit",
    "mgr.operations", "dir.governance", "svp.technology",
]

POLICY_REFS = [
    "SEC-001", "SEC-002", "SEC-003", "NET-001", "NET-002",
    "DAT-001", "DAT-002", "ACC-001", "ACC-002", "ENC-001",
    "DEV-001", "DEV-002", "CLD-001", "CLD-002", "IAM-001",
]

JUSTIFICATIONS = [
    "Required for production incident response — temporary elevated access needed.",
    "Legacy system migration in progress — encryption waiver until Q4 cutover.",
    "Third-party vendor integration requires open firewall rule during onboarding.",
    "Developer sandbox environment needs relaxed controls for POC testing.",
    "Data analytics pipeline requires temporary access to sensitive datasets.",
    "Emergency patch deployment needs admin access to production servers.",
    "Compliance tool migration — existing controls temporarily unavailable.",
    "Business continuity drill requires bypass of standard access controls.",
    "Cross-region data replication needs temporary encryption exemption.",
    "Audit trail system upgrade — temporary direct database access required.",
]

COMPENSATING_CONTROLS = [
    "Enhanced logging enabled; daily review by SOC team.",
    "Network segmentation in place; IDS monitoring active.",
    "Manual encryption at application layer; quarterly key rotation.",
    "VPN-only access; MFA enforced; session recording enabled.",
    "Data masking applied; access limited to aggregated views only.",
    "Privileged session monitoring; 4-hour access window maximum.",
    "Backup controls via secondary firewall; traffic analysis enabled.",
    "Read-only access granted; write operations require secondary approval.",
    "Geo-restriction applied; access limited to corporate IP ranges.",
    "Weekly access review; automated revocation after 72 hours of inactivity.",
]

# ── Reference date ────────────────────────────────────────────────────────────
TODAY = datetime(2026, 6, 20)
YEAR_AGO = TODAY - timedelta(days=365)

NUM_RECORDS = 600
ANOMALY_RATIO = 0.37  # ~37% anomalous per problem statement


def random_date(start: datetime, end: datetime) -> datetime:
    delta = end - start
    return start + timedelta(days=random.randint(0, delta.days))


def generate_registry():
    records = []
    labels = []

    num_anomalous = int(NUM_RECORDS * ANOMALY_RATIO)  # 222
    num_normal = NUM_RECORDS - num_anomalous  # 378

    # ── Generate NORMAL records ───────────────────────────────────────────
    for i in range(num_normal):
        exc_id = f"EXC-{i+1:04d}"
        exc_type = random.choice(EXCEPTION_TYPES)
        risk_level = random.choices(RISK_LEVELS, weights=[40, 35, 20, 5])[0]

        request_date = random_date(YEAR_AGO, TODAY - timedelta(days=30))
        review_date = request_date + timedelta(days=random.randint(1, 14))
        approval_date = review_date + timedelta(days=random.randint(1, 7))
        start_date = approval_date + timedelta(days=random.randint(0, 3))

        # Normal records: reasonable durations
        duration_days = random.randint(30, 150)
        end_date = start_date + timedelta(days=duration_days)

        # Pick a coherent state
        if end_date < TODAY:
            status = random.choices(["EXPIRED", "REVOKED"], weights=[80, 20])[0]
        else:
            status = random.choices(
                ["ACTIVE", "APPROVED", "RENEWAL_REQUESTED", "RE_APPROVED"],
                weights=[50, 20, 15, 15],
            )[0]

        records.append({
            "exception_id": exc_id,
            "exception_type": exc_type,
            "policy_reference": random.choice(POLICY_REFS),
            "department": random.choice(DEPARTMENTS),
            "owner": random.choice(OWNERS),
            "approver": random.choice(APPROVERS),
            "risk_level": risk_level,
            "status": status,
            "justification": random.choice(JUSTIFICATIONS),
            "compensating_controls": random.choice(COMPENSATING_CONTROLS),
            "request_date": request_date.strftime("%Y-%m-%d"),
            "review_date": review_date.strftime("%Y-%m-%d"),
            "approval_date": approval_date.strftime("%Y-%m-%d"),
            "start_date": start_date.strftime("%Y-%m-%d"),
            "end_date": end_date.strftime("%Y-%m-%d"),
            "last_review_date": (
                start_date + timedelta(days=random.randint(10, min(duration_days, 60)))
            ).strftime("%Y-%m-%d"),
            "duration_days": duration_days,
        })

        labels.append({
            "exception_id": exc_id,
            "is_anomaly": 0,
            "anomaly_type": "",
        })

    # ── Generate ANOMALOUS records ────────────────────────────────────────
    anomaly_distribution = {
        "EXPIRED_ACTIVE_EXCEPTION": int(num_anomalous * 0.25),   # 55
        "CRITICAL_RISK_EXCEPTION": int(num_anomalous * 0.20),    # 44
        "LONG_RUNNING_EXCEPTION": int(num_anomalous * 0.20),     # 44
        "HIGH_RISK_LONG_EXCEPTION": int(num_anomalous * 0.20),   # 44
    }
    anomaly_distribution["STALLED_REVIEW"] = num_anomalous - sum(anomaly_distribution.values())

    idx = num_normal
    for anomaly_type, count in anomaly_distribution.items():
        for _ in range(count):
            idx += 1
            exc_id = f"EXC-{idx:04d}"
            exc_type = random.choice(EXCEPTION_TYPES)

            request_date = random_date(YEAR_AGO, TODAY - timedelta(days=60))
            review_date = request_date + timedelta(days=random.randint(1, 14))

            if anomaly_type == "EXPIRED_ACTIVE_EXCEPTION":
                # End date in the past but status is still ACTIVE
                risk_level = random.choice(RISK_LEVELS)
                approval_date = review_date + timedelta(days=random.randint(1, 7))
                start_date = approval_date + timedelta(days=random.randint(0, 3))
                duration_days = random.randint(30, 120)
                end_date = start_date + timedelta(days=duration_days)
                # Force end_date to be in the past
                if end_date >= TODAY:
                    end_date = TODAY - timedelta(days=random.randint(1, 60))
                    duration_days = (end_date - start_date).days
                status = "ACTIVE"  # anomaly: should be EXPIRED

            elif anomaly_type == "CRITICAL_RISK_EXCEPTION":
                # Critical risk — needs immediate review
                risk_level = "CRITICAL"
                approval_date = review_date + timedelta(days=random.randint(1, 7))
                start_date = approval_date + timedelta(days=random.randint(0, 3))
                duration_days = random.randint(60, 200)
                end_date = start_date + timedelta(days=duration_days)
                status = random.choice(["ACTIVE", "APPROVED", "RE_APPROVED"])

            elif anomaly_type == "LONG_RUNNING_EXCEPTION":
                # Active > 180 days without renewal
                risk_level = random.choices(RISK_LEVELS, weights=[30, 40, 25, 5])[0]
                approval_date = review_date + timedelta(days=random.randint(1, 7))
                start_date = approval_date + timedelta(days=random.randint(0, 3))
                duration_days = random.randint(181, 365)
                end_date = start_date + timedelta(days=duration_days)
                status = "ACTIVE"

            elif anomaly_type == "HIGH_RISK_LONG_EXCEPTION":
                # High risk + active > 90 days
                risk_level = "HIGH"
                approval_date = review_date + timedelta(days=random.randint(1, 7))
                start_date = approval_date + timedelta(days=random.randint(0, 3))
                duration_days = random.randint(91, 250)
                end_date = start_date + timedelta(days=duration_days)
                status = "ACTIVE"

            elif anomaly_type == "STALLED_REVIEW":
                # In REVIEWED state > 30 days without decision
                risk_level = random.choice(RISK_LEVELS)
                approval_date = review_date  # never actually approved
                start_date = review_date
                duration_days = random.randint(60, 180)
                end_date = start_date + timedelta(days=duration_days)
                # Force review_date to be > 30 days ago
                if (TODAY - review_date).days < 31:
                    review_date = TODAY - timedelta(days=random.randint(31, 90))
                status = "REVIEWED"  # stalled — no approval

            records.append({
                "exception_id": exc_id,
                "exception_type": exc_type,
                "policy_reference": random.choice(POLICY_REFS),
                "department": random.choice(DEPARTMENTS),
                "owner": random.choice(OWNERS),
                "approver": random.choice(APPROVERS),
                "risk_level": risk_level,
                "status": status,
                "justification": random.choice(JUSTIFICATIONS),
                "compensating_controls": random.choice(COMPENSATING_CONTROLS),
                "request_date": request_date.strftime("%Y-%m-%d"),
                "review_date": review_date.strftime("%Y-%m-%d"),
                "approval_date": approval_date.strftime("%Y-%m-%d"),
                "start_date": start_date.strftime("%Y-%m-%d"),
                "end_date": end_date.strftime("%Y-%m-%d"),
                "last_review_date": (
                    start_date + timedelta(days=random.randint(5, min(duration_days, 45)))
                ).strftime("%Y-%m-%d"),
                "duration_days": duration_days,
            })

            labels.append({
                "exception_id": exc_id,
                "is_anomaly": 1,
                "anomaly_type": anomaly_type,
            })

    # Shuffle to mix normal and anomalous
    combined = list(zip(records, labels))
    random.shuffle(combined)
    records, labels = zip(*combined)

    return list(records), list(labels)


def write_csv(filepath, rows, fieldnames):
    os.makedirs(os.path.dirname(filepath), exist_ok=True)
    with open(filepath, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)
    print(f"  [OK] Written {len(rows)} rows -> {filepath}")


if __name__ == "__main__":
    print("Generating sample GRC data...")
    records, labels = generate_registry()

    registry_fields = [
        "exception_id", "exception_type", "policy_reference", "department",
        "owner", "approver", "risk_level", "status", "justification",
        "compensating_controls", "request_date", "review_date",
        "approval_date", "start_date", "end_date", "last_review_date",
        "duration_days",
    ]
    label_fields = ["exception_id", "is_anomaly", "anomaly_type"]

    write_csv("data/exception_registry.csv", records, registry_fields)
    write_csv("data/exception_labels.csv", labels, label_fields)

    print(f"\nDone! {len(records)} records generated.")
    print(f"  Normal:    {sum(1 for l in labels if l['is_anomaly'] == 0)}")
    print(f"  Anomalous: {sum(1 for l in labels if l['is_anomaly'] == 1)} ({sum(1 for l in labels if l['is_anomaly'] == 1)/len(labels)*100:.1f}%)")
