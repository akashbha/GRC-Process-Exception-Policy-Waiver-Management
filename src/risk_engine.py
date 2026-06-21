"""
src/risk_engine.py — Risk scoring engine for the GRC Exception & Policy Waiver Management system.

This module provides THREE layers of scoring:
  Layer 1: Rule-based base score (type * duration * overdue penalty)
  Layer 2: Multi-exception accumulation (person with 3+ exceptions = HIGH)
  Layer 3: Claude LLM narrative (plain-English explanation per exception)
"""

import sqlite3
import datetime
import json
import time
import os
import sys

# Ensure config and database are accessible
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from src.database import DatabaseManager
import config

# ==============================================================
# SECTION 1 — Scoring constants (module level)
# ==============================================================

from config import get_reference_date
REFERENCE_DATE = get_reference_date()

BASE_TYPE_SCORES = {
    "admin_access":       40,
    "encryption_waiver":  35,
    "data_access":        30,
    "firewall_rule_open": 20,
    "dev_environment":    5,
}

# Multiplier applied based on how long the exception has been active
DURATION_MULTIPLIERS = {
    "under_30":   1.0,   # age_days < 30
    "30_to_90":   1.2,   # 30 <= age_days < 90
    "90_to_180":  1.5,   # 90 <= age_days < 180
    "180_to_365": 2.0,   # 180 <= age_days < 365
    "over_365":   3.0,   # age_days >= 365
}

# Bonus score added when exception is overdue (expired but still ACTIVE)
OVERDUE_PENALTY = 30

# Bonus score added when justification text is vague
VAGUE_JUSTIFICATION_PENALTY = 10

# Phrases that indicate a vague/weak justification
VAGUE_PHRASES = [
    "business need", "emergency", "legacy issue",
    "temporary", "urgent", "asap", "tbd", "n/a",
    "see email", "as discussed", "business critical",
]

# Multi-exception accumulation thresholds per requester
ACCUMULATION_THRESHOLDS = {
    "low":      (1, 2,  0),   # 1-2 exceptions: 0 bonus
    "medium":   (3, 4, 15),   # 3-4 exceptions: +15 bonus
    "high":     (5, 9, 30),   # 5-9 exceptions: +30 bonus
    "critical": (10, 999, 50),# 10+ exceptions: +50 bonus
}

# Final score → risk band mapping
RISK_BANDS = {
    "CRITICAL": 80,   # final_score >= 80
    "HIGH":     55,   # final_score >= 55
    "MEDIUM":   30,   # final_score >= 30
    "LOW":       0,   # final_score < 30
}

# ==============================================================
# SECTION 2 — RiskScorer class
# ==============================================================

class RiskScorer:
    """
    Computes a weighted composite risk score for every exception.
    Score = (base_type_score × duration_multiplier)
            + overdue_penalty
            + vague_justification_penalty
            + accumulation_bonus
    Capped at 100.
    """

    def __init__(self, db_manager: DatabaseManager):
        """Initialise RiskScorer with a DatabaseManager instance."""
        self.db = db_manager
        self.conn = db_manager.get_connection()

    def _get_duration_multiplier(self, age_days: int) -> float:
        """
        Return the correct multiplier from DURATION_MULTIPLIERS
        based on age_days value.
        """
        if age_days < 30:
            return DURATION_MULTIPLIERS["under_30"]
        elif age_days < 90:
            return DURATION_MULTIPLIERS["30_to_90"]
        elif age_days < 180:
            return DURATION_MULTIPLIERS["90_to_180"]
        elif age_days < 365:
            return DURATION_MULTIPLIERS["180_to_365"]
        else:
            return DURATION_MULTIPLIERS["over_365"]

    def _is_vague_justification(self, justification: str) -> bool:
        """
        Return True if justification contains any phrase from VAGUE_PHRASES.
        Case-insensitive check.
        """
        if not justification:
            return True
        just_lower = justification.lower()
        for phrase in VAGUE_PHRASES:
            if phrase in just_lower:
                return True
        return False

    def _get_accumulation_bonus(self, requester: str, active_count: int) -> float:
        """
        Look up ACCUMULATION_THRESHOLDS and return the bonus score
        for a requester who has active_count active exceptions.
        """
        for _, (min_c, max_c, bonus) in ACCUMULATION_THRESHOLDS.items():
            if min_c <= active_count <= max_c:
                return float(bonus)
        return 0.0

    def score_single(self, exception_id: str) -> dict:
        """
        Compute full risk score for one exception.
        """
        from config import get_reference_date
        today = get_reference_date()
        try:
            cursor = self.conn.cursor()
            
            # 1. SELECT all columns FROM exceptions WHERE exception_id = ?
            cursor.execute("SELECT * FROM exceptions WHERE exception_id = ?", (exception_id,))
            row = cursor.fetchone()
            if not row:
                raise ValueError(f"Exception {exception_id} not found.")
            
            # 2. Compute base_score = BASE_TYPE_SCORES.get(type, 10)
            base_score = BASE_TYPE_SCORES.get(row["type"], 10)
            
            # 3. Compute duration_multiplier = _get_duration_multiplier(age_days)
            duration_multiplier = self._get_duration_multiplier(row["age_days"])
            
            # 4. weighted = base_score × duration_multiplier
            weighted = base_score * duration_multiplier
            
            # 5. overdue_add = OVERDUE_PENALTY if is_overdue == 1 else 0
            overdue_add = OVERDUE_PENALTY if row["is_overdue"] == 1 else 0
            
            # 6. vague_add = VAGUE_JUSTIFICATION_PENALTY
            justification = row["justification"] or ""
            vague_add = VAGUE_JUSTIFICATION_PENALTY if self._is_vague_justification(justification) else 0
            
            # 7. Count active exceptions for this requester
            cursor.execute("""
                SELECT COUNT(*) FROM exceptions
                WHERE requester = ? AND status = 'ACTIVE' AND exception_id != ?
            """, (row["requester"], exception_id))
            active_count = cursor.fetchone()[0]
            
            # The requester currently has this exception, so we consider it if it's ACTIVE
            total_active = active_count + (1 if row["status"] == "ACTIVE" else 0)
            
            # 8. accumulation_bonus
            accumulation_bonus = self._get_accumulation_bonus(row["requester"], total_active)
            
            # 9. final_score = min(100, ...)
            final_score = min(100.0, weighted + overdue_add + vague_add + accumulation_bonus)
            
            # 10. risk_band
            risk_band = "LOW"
            if final_score >= RISK_BANDS["CRITICAL"]:
                risk_band = "CRITICAL"
            elif final_score >= RISK_BANDS["HIGH"]:
                risk_band = "HIGH"
            elif final_score >= RISK_BANDS["MEDIUM"]:
                risk_band = "MEDIUM"
                
            # 11. UPDATE risk_scores
            cursor.execute("""
                UPDATE risk_scores SET
                  base_score = ?,
                  duration_multiplier = ?,
                  accumulation_bonus = ?,
                  final_score = ?,
                  severity = ?,
                  scored_at = datetime('now')
                WHERE exception_id = ?
            """, (base_score, duration_multiplier, accumulation_bonus, final_score, risk_band, exception_id))
            
            # 12. UPDATE exceptions
            cursor.execute("""
                UPDATE exceptions SET
                  risk_score = ?,
                  updated_at = datetime('now')
                WHERE exception_id = ?
            """, (final_score, exception_id))
            
            # 13. Return dict
            return {
                "exception_id": exception_id,
                "type": row["type"],
                "base_score": float(base_score),
                "duration_multiplier": float(duration_multiplier),
                "overdue_penalty": float(overdue_add),
                "vague_penalty": float(vague_add),
                "accumulation_bonus": float(accumulation_bonus),
                "final_score": float(final_score),
                "risk_band": risk_band,
                "age_days": row["age_days"],
                "is_overdue": bool(row["is_overdue"]),
                "justification": justification,
                "requester": row["requester"]
            }
        except sqlite3.Error as e:
            raise RuntimeError(f"Database error scoring single exception: {e}")

    def score_all(self) -> dict:
        """
        Run score_single() for every exception in the DB.
        """
        cursor = self.conn.cursor()
        cursor.execute("SELECT exception_id FROM exceptions ORDER BY exception_id")
        exception_ids = [r["exception_id"] for r in cursor.fetchall()]
        
        results = []
        by_risk_band = {"CRITICAL": 0, "HIGH": 0, "MEDIUM": 0, "LOW": 0}
        
        for i, eid in enumerate(exception_ids):
            res = self.score_single(eid)
            results.append(res)
            by_risk_band[res["risk_band"]] += 1
            
            # Batch commit
            if (i + 1) % 50 == 0:
                self.conn.commit()
            if (i + 1) % 100 == 0:
                print(f"  Scored {i+1}/{len(exception_ids)}...")
                
        self.conn.commit()
        
        # Sort for top 10
        results.sort(key=lambda x: x["final_score"], reverse=True)
        top_10 = results[:10]
        
        # Discover multi-exception offenders
        offenders_dict = {}
        for r in results:
            req = r["requester"]
            if req not in offenders_dict:
                cursor.execute("SELECT COUNT(*) FROM exceptions WHERE requester = ? AND status = 'ACTIVE'", (req,))
                count = cursor.fetchone()[0]
                if count >= 3:
                    bonus = self._get_accumulation_bonus(req, count)
                    offenders_dict[req] = {"requester": req, "active_count": count, "bonus": bonus}
        
        multi_exception_offenders = list(offenders_dict.values())
        multi_exception_offenders.sort(key=lambda x: x["active_count"], reverse=True)
        
        print("\n  === Risk Scoring Summary ===")
        print(f"  Total scored     : {len(exception_ids)}")
        print("\n  Score distribution:")
        for band in ["CRITICAL", "HIGH", "MEDIUM", "LOW"]:
            count = by_risk_band[band]
            pct = (count / len(exception_ids) * 100) if exception_ids else 0
            print(f"    {band:8s} (>={RISK_BANDS[band]:2d}) : {count:3d}  ({pct:.1f}%)")
            
        print("\n  Top 5 highest risk exceptions:")
        for i, r in enumerate(results[:5], 1):
            print(f"    {i}. {r['exception_id']} | {r['type'][:12]:12s} | score: {r['final_score']:g} | {r['risk_band']}")
            
        print("\n  Multi-exception offenders (3+ active):")
        for off in multi_exception_offenders:
            print(f"    {off['requester']:14s}: {off['active_count']} active exceptions (+{off['bonus']:g} accumulation bonus)")
            
        print("  ============================")
        
        return {
            "total_scored": len(exception_ids),
            "by_risk_band": by_risk_band,
            "top_10_risky": top_10,
            "multi_exception_offenders": multi_exception_offenders
        }

# ==============================================================
# SECTION 3 — MultiExceptionAnalyzer class
# ==============================================================

class MultiExceptionAnalyzer:
    """
    Detects requesters who have accumulated multiple active exceptions —
    a key abuse indicator from the PS1 problem statement.
    """

    def __init__(self, db_manager: DatabaseManager):
        self.db = db_manager
        self.conn = db_manager.get_connection()

    def get_offenders(self, min_exceptions: int = 3) -> list:
        """
        Find all requesters with >= min_exceptions ACTIVE exceptions.
        """
        try:
            cursor = self.conn.cursor()
            cursor.execute("""
                SELECT requester,
                       COUNT(*) as active_count,
                       string_agg(exception_id, ',') as exception_ids,
                       string_agg(type, ',') as types,
                       MAX(risk_score) as max_score,
                       string_agg(risk_level, ',') as risk_levels
                FROM exceptions
                WHERE status = 'ACTIVE'
                GROUP BY requester
                HAVING COUNT(*) >= ?
                ORDER BY active_count DESC
            """, (min_exceptions,))
            rows = cursor.fetchall()
            
            results = []
            for row in rows:
                types = row["types"].split(",") if row["types"] else []
                has_admin = "admin_access" in types
                has_critical_combo = has_admin and ("data_access" in types or "encryption_waiver" in types)
                
                results.append({
                    "requester": row["requester"],
                    "active_count": row["active_count"],
                    "exception_ids": row["exception_ids"].split(",") if row["exception_ids"] else [],
                    "types": types,
                    "max_score": row["max_score"] or 0.0,
                    "has_critical_combo": has_critical_combo
                })
            return results
        except sqlite3.Error as e:
            raise RuntimeError(f"Database error in get_offenders: {e}")

    def get_dangerous_combos(self) -> list:
        """
        Find requesters who have the most dangerous exception combinations.
        """
        offenders = self.get_offenders(min_exceptions=2)
        combos = []
        for off in offenders:
            if off["has_critical_combo"]:
                combo_types = set()
                combo_ids = []
                for t, eid in zip(off["types"], off["exception_ids"]):
                    if t in ("admin_access", "encryption_waiver", "data_access", "firewall_rule_open"):
                        combo_types.add(t)
                        combo_ids.append(eid)
                
                # Retrieve combined score dynamically if needed or just use max_score
                # Using max_score as proxy for combined danger
                combos.append({
                    "requester": off["requester"],
                    "combo": list(combo_types),
                    "exception_ids": combo_ids,
                    "combined_score": off["max_score"],
                    "recommendation": "Immediate review — dangerous privilege combination"
                })
        return combos

    def save_accumulation_alerts(self) -> int:
        """
        For each offender found by get_offenders(min_exceptions=3):
        INSERT into alerts table.
        """
        offenders = self.get_offenders(min_exceptions=3)
        count = 0
        try:
            cursor = self.conn.cursor()
            for off in offenders:
                active_count = off["active_count"]
                severity = "HIGH" if active_count >= 5 else "MEDIUM"
                first_id = off["exception_ids"][0]
                requester = off["requester"]
                message = f"{requester} has {active_count} active exceptions — potential privilege accumulation abuse"
                
                cursor.execute("""
                    INSERT INTO alerts (exception_id, alert_type, severity, message, is_resolved)
                    VALUES (?, ?, ?, ?, 0)
                """, (first_id, "MULTI_EXCEPTION_ACCUMULATION", severity, message))
                count += 1
            self.conn.commit()
            return count
        except sqlite3.Error as e:
            raise RuntimeError(f"Database error in save_accumulation_alerts: {e}")

# ==============================================================
# SECTION 4 — LLMNarrativeGenerator class
# ==============================================================

from src.compliance import get_compliance_mapping

class LLMNarrativeGenerator:
    """
    Calls the Google Gemini API to generate plain-English risk
    narratives and specific remediation recommendations for HIGH
    and CRITICAL exceptions.
    """

    def __init__(self, db_manager: DatabaseManager):
        self.db = db_manager
        self.conn = db_manager.get_connection()
        import google.generativeai as genai
        genai.configure(api_key=config.GEMINI_API_KEY)
        self.model = genai.GenerativeModel("gemini-2.5-flash")

    def _build_prompt(self, exception: dict) -> str:
        """
        Build the prompt string to send to Claude.
        """
        exc_type = exception.get('type', '')
        compliance_mapping = get_compliance_mapping()
        compliance_impacts = compliance_mapping.get(exc_type, [])
        compliance_str = ", ".join(compliance_impacts) if compliance_impacts else "Unknown Frameworks"

        return f"""You are a cybersecurity GRC (Governance, Risk & Compliance) analyst
at a major bank. Analyse this policy exception and respond in JSON only.

Exception details:
- ID: {exception.get('exception_id', '')}
- Type: {exception.get('type', '')}
- Requester: {exception.get('requester', '')}
- Approver: {exception.get('approver', '')}
- Justification given: "{exception.get('justification', '')}"
- Start date: {exception.get('start_date', '')}
- End date: {exception.get('end_date', '')}
- Current status: {exception.get('status', '')}
- Risk level: {exception.get('risk_level', '')}
- Age (days): {exception.get('age_days', '')}
- Is overdue: {exception.get('is_overdue', '')}
- Risk score: {exception.get('final_score', '')}/100
- Anomaly detected: {exception.get('anomaly_type', '')}
- Compliance Impact: {compliance_str}

IMPORTANT INSTRUCTION: Your `risk_explanation` MUST explicitly contain the following sentence verbatim:
"This exception impacts {compliance_str} controls and requires review."

Respond with ONLY this JSON structure, no other text:
{{
  "risk_explanation": "2-3 sentence plain-English explanation of why this exception is risky, including the mandatory compliance impact sentence.",
  "recommendation": "One specific action: REVOKE / ESCALATE / REVIEW, with exact reason and suggested deadline",
  "justification_quality": "ADEQUATE / VAGUE / MISSING",
  "justification_reason": "One sentence on why the justification is or is not sufficient",
  "urgency": "IMMEDIATE / THIS_WEEK / THIS_MONTH"
}}
"""

    def generate_for_exception(self, exception_id: str) -> dict:
        """
        Generate narrative for a single exception.
        """
        try:
            cursor = self.conn.cursor()
            # 1. Fetch exception + risk_score data from DB
            cursor.execute("""
                SELECT e.*, r.final_score, r.anomaly_type, r.llm_narrative 
                FROM exceptions e
                LEFT JOIN risk_scores r ON e.exception_id = r.exception_id
                WHERE e.exception_id = ?
            """, (exception_id,))
            row = cursor.fetchone()
            
            if not row:
                raise ValueError(f"Exception {exception_id} not found.")
                
            # 2. Check if llm_narrative already exists
            if row["llm_narrative"] is not None and str(row["llm_narrative"]).strip() != "":
                return {
                    "exception_id": exception_id,
                    "narrative": {"cached_summary": row["llm_narrative"]},
                    "cached": True
                }
                
            # 3. Build prompt
            prompt = self._build_prompt(dict(row))
            
            # 4. Call Gemini API
            try:
                import google.generativeai as genai
                response = self.model.generate_content(
                    prompt,
                    generation_config=genai.types.GenerationConfig(
                        max_output_tokens=400,
                        response_mime_type="application/json",
                    ),
                )
                response_text = response.text
                
                # 5. Parse response
                narrative = json.loads(response_text)
            except Exception as e:
                # Fallback on failure
                exception_type = row["type"].replace("_", " ") if "type" in row.keys() else "policy exception"
                compliance_mapping = get_compliance_mapping()
                compliance_impacts = compliance_mapping.get(row.get('type', ''), [])
                compliance_str = ", ".join(compliance_impacts) if compliance_impacts else "Unknown Frameworks"
                narrative = {
                    "risk_explanation": f"Automated narrative generation unavailable due to API limits. This {exception_type} presents an elevated security risk given its context and duration, warranting closer inspection. This exception impacts {compliance_str} controls and requires review.",
                    "recommendation": "Manual review required to validate risk posture",
                    "justification_quality": "UNKNOWN",
                    "justification_reason": "API unavailable for detailed justification analysis.",
                    "urgency": "THIS_WEEK"
                }
                
            # 6. UPDATE risk_scores
            cursor.execute("""
                UPDATE risk_scores SET
                  llm_narrative = ?,
                  llm_recommendation = ?,
                  scored_at = datetime('now')
                WHERE exception_id = ?
            """, (narrative.get("risk_explanation", ""), narrative.get("recommendation", ""), exception_id))
            self.conn.commit()
            
            # 7. Sleep to avoid rate limits
            time.sleep(0.5)
            
            # 8. Return
            return {
                "exception_id": exception_id,
                "narrative": narrative,
                "cached": False
            }
        except sqlite3.Error as e:
            raise RuntimeError(f"Database error generating narrative: {e}")

    def generate_batch(self, risk_band: str = "HIGH", limit: int = 20) -> dict:
        """
        Generate narratives for top exceptions by risk band.
        """
        cursor = self.conn.cursor()
        cursor.execute("""
            SELECT e.exception_id, r.final_score, r.llm_narrative
            FROM exceptions e
            JOIN risk_scores r ON e.exception_id = r.exception_id
            WHERE r.severity IN ('HIGH', 'CRITICAL')
                  AND (r.llm_narrative IS NULL OR r.llm_narrative = '')
            ORDER BY r.final_score DESC
            LIMIT ?
        """, (limit,))
        rows = cursor.fetchall()
        
        generated = 0
        cached = 0
        failed = 0
        results = []
        
        for i, row in enumerate(rows, 1):
            eid = row["exception_id"]
            score = row["final_score"]
            print(f"  Generating narrative {i}/{len(rows)}: {eid} (score: {score:g})...")
            try:
                res = self.generate_for_exception(eid)
                if res["cached"]:
                    cached += 1
                else:
                    generated += 1
                results.append(res)
            except Exception as e:
                failed += 1
                print(f"    Failed for {eid}: {e}")
                
        print("\n  === LLM Narrative Generation ===")
        print(f"  Generated : {generated:2d}")
        print(f"  Cached    : {cached:2d}")
        print(f"  Failed    : {failed:2d}")
        print("  ================================\n")
        
        return {
            "generated": generated,
            "cached": cached,
            "failed": failed,
            "results": results
        }
