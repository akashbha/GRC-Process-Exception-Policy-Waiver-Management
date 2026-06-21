from fpdf import FPDF
from src.database import DatabaseManager
from src.state_machine import LifecycleManager
from src.alert_system import AlertSummaryReporter
from config import get_reference_date
import json
import os

class PDFReportGenerator:
    def __init__(self, db: DatabaseManager):
        self.db = db
        self.ref_date = get_reference_date().isoformat()

    def generate_pdf_bytes(self) -> bytes:
        conn = self.db.get_connection()
        
        # 1. Fetch all exceptions to process in-memory (much faster than multiple queries)
        exceptions = conn.execute("SELECT * FROM exceptions").fetchall()
        
        total_exc = len(exceptions)
        total_active = 0
        approved_exc = 0
        overdue_review = 0
        expired_not_revoked = 0
        
        risk_counts = {"CRITICAL": 0, "HIGH": 0, "MEDIUM": 0, "LOW": 0}
        expiring_month = 0
        type_counts = {}
        requester_counts = {}
        
        for row in exceptions:
            st = row["status"]
            if st not in ('REQUESTED', 'PENDING_REVIEW'):
                approved_exc += 1
                
            if st == 'PENDING_REVIEW' and row["age_days"] > 30:
                overdue_review += 1
                
            if row["is_overdue"] == 1:
                expired_not_revoked += 1
                
            if st == 'ACTIVE':
                total_active += 1
                r = row["risk_level"]
                t = row["type"]
                req = row["requester"]
                dte = row["days_to_expiry"]
                
                risk_counts[r] = risk_counts.get(r, 0) + 1
                type_counts[t] = type_counts.get(t, 0) + 1
                requester_counts[req] = requester_counts.get(req, 0) + 1
                
                if 0 <= dte <= 30:
                    expiring_month += 1

        high_risk = risk_counts["HIGH"] + risk_counts["CRITICAL"]
        medium_risk = risk_counts["MEDIUM"]
        low_risk = risk_counts["LOW"]
        
        approval_pct = int((approved_exc / total_exc * 100)) if total_exc > 0 else 100

        # 2. Top High-Risk Exceptions
        top_exceptions = conn.execute("""
            SELECT e.exception_id, e.type, e.requester, e.start_date, e.age_days, r.final_score
            FROM exceptions e
            JOIN risk_scores r ON e.exception_id = r.exception_id
            WHERE e.status = 'ACTIVE' AND e.risk_level IN ('HIGH', 'CRITICAL')
            ORDER BY r.final_score DESC LIMIT 3
        """).fetchall()

        # 3. Compliance Impact
        from src.compliance import get_compliance_mapping
        compliance_map = get_compliance_mapping()
        
        framework_counts = {
            "NIST AC-2": 0, "NIST AC-6": 0, "GDPR Article 25": 0,
            "PCI-DSS": 0, "SOX ITGC": 0, "CIS Controls": 0
        }
        
        for t, c in type_counts.items():
            fw_list = compliance_map.get(t, [])
            for fw in fw_list:
                if "CIS Control" in fw:
                    framework_counts["CIS Controls"] += c
                elif fw in framework_counts:
                    framework_counts[fw] += c
                else:
                    framework_counts[fw] = framework_counts.get(fw, 0) + c

        # 4. Top Risk Hotspots (Top 5 Requesters)
        top_reqs = sorted(requester_counts.items(), key=lambda x: x[1], reverse=True)[:5]

        # 5. Anomaly Summary
        anomalies = conn.execute("""
            SELECT anomaly_type, count(*) as cnt 
            FROM risk_scores WHERE anomaly_type IS NOT NULL 
            GROUP BY anomaly_type
        """).fetchall()
        anomaly_counts = {a["anomaly_type"]: a["cnt"] for a in anomalies}

        # Build text
        lines = []
        lines.append("EXCEPTION PORTFOLIO SUMMARY")
        lines.append("===========================")
        lines.append(f"Report Date: {self.ref_date}")
        lines.append("")
        lines.append("EXECUTIVE SUMMARY")
        lines.append("")
        lines.append(f"Total Active Exceptions: {total_active}")
        lines.append(f"  - HIGH/CRITICAL Risk: {high_risk} (requires immediate attention)")
        lines.append(f"  - MEDIUM Risk: {medium_risk}")
        lines.append(f"  - LOW Risk: {low_risk}")
        lines.append("")
        lines.append(f"Expiring This Month: {expiring_month}")
        lines.append(f"Expired (Not Revoked): {expired_not_revoked} (should be closed)")
        lines.append("")
        
        lines.append("BREAKDOWN BY TYPE")
        lines.append("")
        for k, v in type_counts.items():
            lines.append(f"{k.replace('_', ' ').title()}: {v}")
        
        lines.append("")
        lines.append("TOP HIGH-RISK EXCEPTIONS")
        lines.append("")
        for i, exc in enumerate(top_exceptions):
            lines.append(f"{i+1}. {exc['exception_id']} {exc['type'].replace('_', ' ')} (since {exc['start_date']}) - {exc['age_days']} DAYS OLD")

        lines.append("")
        lines.append("RECOMMENDATIONS")
        lines.append("")
        for exc in top_exceptions:
            lines.append(f"-> Review & revoke {exc['type'].replace('_', ' ')} for {exc['exception_id']} (High risk, {exc['age_days']} days active)")

        lines.append("")
        lines.append("COMPLIANCE IMPACT")
        lines.append("")
        target_frameworks = ["NIST AC-2", "NIST AC-6", "GDPR Article 25", "PCI-DSS", "SOX ITGC", "CIS Controls"]
        for fw in target_frameworks:
            lines.append(f"{fw}: {framework_counts.get(fw, 0)} active exceptions")

        lines.append("")
        lines.append("TOP RISK HOTSPOTS")
        lines.append("")
        for req, cnt in top_reqs:
            lines.append(f"{req}: {cnt} active exceptions")

        lines.append("")
        lines.append("ANOMALY SUMMARY")
        lines.append("")
        target_anomalies = [
            "EXPIRED_ACTIVE_EXCEPTION", "LONG_RUNNING_EXCEPTION", 
            "HIGH_RISK_LONG_EXCEPTION", "STALLED_REVIEW", "CRITICAL_RISK_EXCEPTION"
        ]
        for anom in target_anomalies:
            lines.append(f"{anom}: {anomaly_counts.get(anom, 0)}")

        lines.append("")
        lines.append("NEXT AUDIT READINESS")
        lines.append("")
        lines.append(" All exceptions documented")
        lines.append(f" {approval_pct}% have approvals recorded")
        lines.append(f" {overdue_review} exceptions overdue for review")
        lines.append(f" {expired_not_revoked} exceptions not revoked after expiry")

        # Generate PDF
        pdf = FPDF()
        pdf.add_page()
        pdf.set_font("Courier", size=10)
        
        for line in lines:
            # Use txt and ln=1 for maximum compatibility with both fpdf and fpdf2
            pdf.cell(0, 5, txt=str(line), ln=1)
            
        out = pdf.output()
        if isinstance(out, str):
            return out.encode('latin-1', errors='replace')
        return bytes(out)
