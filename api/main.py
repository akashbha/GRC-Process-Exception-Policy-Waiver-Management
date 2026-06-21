"""
FastAPI Backend for GRC Exception & Policy Waiver Management System.
"""
from fastapi import FastAPI, HTTPException, Query, Path
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, Response
from pydantic import BaseModel
from typing import Optional, List, Dict, Any
import sqlite3
import datetime
import json
import os
import sys

if sys.stdout.encoding != 'utf-8':
    sys.stdout.reconfigure(encoding='utf-8')

# Add parent directory to sys.path to allow imports from src
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.database import DatabaseManager
from src.state_machine import (
    ExceptionStateMachine, AnomalyDetector, LifecycleManager
)
from src.risk_engine import RiskScorer, LLMNarrativeGenerator, MultiExceptionAnalyzer
from src.alert_system import (
    AlertEngine, AlertConsolidator, AlertSummaryReporter
)
from src.compliance import get_compliance_mapping
import config
from config import get_reference_date

REFERENCE_DATE = get_reference_date()

# ==============================================================
# SECTION 1 — App setup
# ==============================================================

app = FastAPI(
    title="GRC Exception & Policy Waiver Management API",
    description="""
    Societe Generale Hackathon — PS1
    Centralises, tracks, scores and audits all security policy
    exceptions across the enterprise.
    """,
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

def get_db():
    """Return a DatabaseManager instance. Called per request."""
    return DatabaseManager()

# ==============================================================
# SECTION 7 — Global error handling
# ==============================================================

@app.exception_handler(404)
async def not_found_exception_handler(request, exc):
    return JSONResponse(status_code=404, content={"error": "Not found", "detail": getattr(exc, "detail", str(exc))})

@app.exception_handler(500)
async def internal_error_handler(request, exc):
    return JSONResponse(status_code=500, content={"error": "Internal server error", "detail": getattr(exc, "detail", str(exc))})

# ==============================================================
# SECTION 9 — Startup event
# ==============================================================

@app.on_event("startup")
async def startup_event():
    """
    On server start:
    1. Verify DB exists and has data
    2. Print startup banner
    """
    try:
        db = get_db()
        conn = db.get_connection()
        count = conn.execute("SELECT COUNT(*) FROM exceptions").fetchone()[0]
        db.close()
    except Exception as e:
        count = "ERROR"

    banner = f"""
      ╔══════════════════════════════════════════════╗
      ║   GRC Exception Management API — v1.0.0     ║
      ║   Societe Generale Hackathon — PS1           ║
      ║   Reference date : {get_reference_date().isoformat()}               ║
      ║   Exceptions loaded : {count:<22}║
      ║   Swagger docs : http://localhost:8000/docs  ║
      ╚══════════════════════════════════════════════╝
    """
    print(banner)


# ==============================================================
# Models for POST Requests
# ==============================================================

class TransitionRequest(BaseModel):
    to_state: str
    performed_by: str
    notes: Optional[str] = ""

class RevokeRequest(BaseModel):
    performed_by: str
    reason: Optional[str] = ""

class ResolveAlertRequest(BaseModel):
    resolved_by: str

class CreateExceptionRequest(BaseModel):
    type: str
    requester: str
    approver: str
    justification: str
    end_date: str

# ==============================================================
# SECTION 2 — Root + health endpoints
# ==============================================================

@app.get("/")
def read_root():
    """Return API metadata and status."""
    try:
        return {
            "service": "GRC Exception Management API",
            "version": "1.0.0",
            "status": "running",
            "reference_date": get_reference_date().isoformat(),
            "docs": "/docs"
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/health")
def read_health():
    """Check database connectivity."""
    db = None
    try:
        db = get_db()
        conn = db.get_connection()
        
        count = conn.execute("SELECT COUNT(*) FROM exceptions").fetchone()[0]
        return {
            "status": "healthy",
            "db_connected": True,
            "exception_count": count,
            "reference_date": get_reference_date().isoformat(),
            "timestamp": datetime.datetime.now().isoformat()
        }
    except Exception as e:
        raise HTTPException(status_code=503, detail={"status": "unhealthy", "error": str(e)})
    finally:
        if db:
            db.close()

@app.get("/config/compliance-mapping")
def read_compliance_mapping():
    """Return the compliance mapping for the frontend."""
    try:
        return get_compliance_mapping()
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

# ==============================================================
# SECTION 3 — /exceptions routes
# ==============================================================

@app.post("/exceptions")
def create_exception(req: CreateExceptionRequest):
    """Create a new exception request."""
    db = None
    try:
        db = get_db()
        conn = db.get_connection()
        
        
        import random
        today = datetime.date.today().strftime("%Y%m%d")
        rand_suffix = random.randint(1000, 9999)
        exception_id = f"EXC-{today}-{rand_suffix}"
        start_date = datetime.date.today().isoformat()
        
        conn.execute("""
            INSERT INTO exceptions (
                exception_id, type, requester, approver, 
                justification, start_date, end_date, 
                status, risk_level, renewal_count
            ) VALUES (?, ?, ?, ?, ?, ?, ?, 'PENDING_REVIEW', 'MEDIUM', 0)
        """, (
            exception_id, req.type, req.requester, req.approver,
            req.justification, start_date, req.end_date
        ))
        
        conn.execute("""
            INSERT INTO lifecycle_events (exception_id, from_state, to_state, event_type, performed_by, notes)
            VALUES (?, NULL, 'REQUESTED', 'CREATED', ?, 'Initial exception creation')
        """, (exception_id, req.requester))
        
        conn.execute("""
            INSERT INTO audit_log (exception_id, action, performed_by, details)
            VALUES (?, 'INSERT', ?, ?)
        """, (exception_id, req.requester, json.dumps({
            "type": req.type, "end_date": req.end_date, "status": "PENDING_REVIEW"
        })))
        
        conn.commit()
        return {"status": "success", "exception_id": exception_id}
        
    except Exception as e:
        if db and hasattr(db, 'get_connection'):
            conn.rollback()
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        if db:
            db.close()

@app.get("/exceptions/search")
def search_exceptions(q: str = Query(..., min_length=2)):
    """Search across exception ID, requester, approver, justification."""
    db = None
    try:
        db = get_db()
        conn = db.get_connection()
        
        
        search_pattern = f"%{q}%"
        query = """
            SELECT e.*, r.final_score, r.severity
            FROM exceptions e
            LEFT JOIN risk_scores r ON e.exception_id = r.exception_id
            WHERE e.exception_id LIKE ?
               OR e.requester LIKE ?
               OR e.approver LIKE ?
               OR e.justification LIKE ?
            ORDER BY r.final_score DESC
            LIMIT 50
        """
        rows = conn.execute(query, (search_pattern, search_pattern, search_pattern, search_pattern)).fetchall()
        return [dict(row) for row in rows]
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        if db:
            db.close()

@app.get("/exceptions")
def list_exceptions(
    status: Optional[str] = None,
    risk_level: Optional[str] = None,
    type: Optional[str] = None,
    requester: Optional[str] = None,
    overdue_only: bool = False,
    limit: int = 100,
    offset: int = 0
):
    """List and filter exceptions."""
    db = None
    try:
        limit = min(limit, 600)
        db = get_db()
        conn = db.get_connection()
        
        
        base_query = """
            SELECT e.*, r.final_score, r.anomaly_type,
                   r.llm_narrative, r.llm_recommendation
            FROM exceptions e
            LEFT JOIN risk_scores r ON e.exception_id = r.exception_id
            WHERE 1=1
        """
        count_query = "SELECT COUNT(*) FROM exceptions e WHERE 1=1"
        params = []
        conditions = ""
        
        if status:
            conditions += " AND e.status = ?"
            params.append(status)
        if risk_level:
            conditions += " AND e.risk_level = ?"
            params.append(risk_level)
        if type:
            conditions += " AND e.type = ?"
            params.append(type)
        if requester:
            conditions += " AND e.requester LIKE ?"
            params.append(f"%{requester}%")
        if overdue_only:
            conditions += " AND e.is_overdue = 1"
            
        # Get total count before pagination
        total = conn.execute(count_query + conditions, params).fetchone()[0]
        
        # Add order and pagination
        final_query = base_query + conditions + " ORDER BY r.final_score DESC NULLS LAST LIMIT ? OFFSET ?"
        params.extend([limit, offset])
        
        rows = conn.execute(final_query, params).fetchall()
        
        return {
            "total": total,
            "limit": limit,
            "offset": offset,
            "exceptions": [dict(row) for row in rows]
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        if db:
            db.close()

@app.get("/exceptions/{exception_id}")
def get_exception(exception_id: str):
    """Get full details for a single exception including alerts and lifecycle history."""
    db = None
    try:
        db = get_db()
        conn = db.get_connection()
        
        
        # Get exception
        exc_row = conn.execute("SELECT * FROM exceptions WHERE exception_id = ?", (exception_id,)).fetchone()
        if not exc_row:
            raise HTTPException(status_code=404, detail=f"Exception {exception_id} not found")
            
        # Get risk score
        risk_row = conn.execute("SELECT final_score, anomaly_type, severity, llm_narrative, llm_recommendation FROM risk_scores WHERE exception_id = ?", (exception_id,)).fetchone()
        
        # Get alerts
        alert_rows = conn.execute("SELECT * FROM alerts WHERE exception_id = ? ORDER BY created_at DESC", (exception_id,)).fetchall()
        
        # Get lifecycle history
        lifecycle_rows = conn.execute("SELECT * FROM lifecycle_events WHERE exception_id = ? ORDER BY created_at DESC", (exception_id,)).fetchall()
        
        return {
            "exception": dict(exc_row),
            "risk": dict(risk_row) if risk_row else None,
            "alerts": [dict(r) for r in alert_rows],
            "lifecycle_history": [dict(r) for r in lifecycle_rows]
        }
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        if db:
            db.close()

@app.post("/exceptions/{exception_id}/transition")
def transition_exception(exception_id: str, request: TransitionRequest):
    """Transition an exception to a new state."""
    db = None
    try:
        db = get_db()
        conn = db.get_connection()
        
        exc_row = conn.execute("SELECT exception_id FROM exceptions WHERE exception_id = ?", (exception_id,)).fetchone()
        if not exc_row:
            raise HTTPException(status_code=404, detail=f"Exception {exception_id} not found")
            
        sm = ExceptionStateMachine(db, exception_id)
        try:
            result = sm.transition(request.to_state, request.performed_by, request.notes)
            return result
        except ValueError as e:
            raise HTTPException(status_code=400, detail=str(e))
            
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        if db:
            db.close()

@app.post("/exceptions/{exception_id}/revoke")
def revoke_exception(exception_id: str, request: RevokeRequest):
    """Shortcut to revoke an exception."""
    db = None
    try:
        db = get_db()
        conn = db.get_connection()
        
        exc_row = conn.execute("SELECT exception_id FROM exceptions WHERE exception_id = ?", (exception_id,)).fetchone()
        if not exc_row:
            raise HTTPException(status_code=404, detail=f"Exception {exception_id} not found")
            
        sm = ExceptionStateMachine(db, exception_id)
        try:
            result = sm.revoke(request.performed_by, request.reason)
            return {
                "exception_id": exception_id,
                "result": result,
                "message": f"Exception {exception_id} successfully revoked."
            }
        except ValueError as e:
            raise HTTPException(status_code=400, detail=str(e))
            
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        if db:
            db.close()

# ==============================================================
# SECTION 4 — /alerts routes
# ==============================================================

@app.get("/alerts/summary")
def get_alert_summary():
    """Get the executive alert summary."""
    db = None
    try:
        db = get_db()
        reporter = AlertSummaryReporter(db)
        return reporter.get_executive_summary()
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        if db:
            db.close()

@app.get("/alerts/consolidated")
def get_consolidated_alerts():
    """Get grouped alerts and noise reduction stats."""
    db = None
    try:
        db = get_db()
        consolidator = AlertConsolidator(db)
        incidents = consolidator.consolidate_by_exception()
        requester_risk = consolidator.consolidate_by_requester()
        noise_stats = consolidator.get_noise_reduction_stats()
        
        return {
            "incidents": incidents,
            "noise_stats": noise_stats,
            "requester_risk": requester_risk
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        if db:
            db.close()

@app.get("/alerts")
def list_alerts(
    severity: Optional[str] = None,
    alert_type: Optional[str] = None,
    is_resolved: bool = False,
    limit: int = 50
):
    """List and filter alerts."""
    db = None
    try:
        db = get_db()
        conn = db.get_connection()
        
        
        query = """
            SELECT a.*, e.type as exception_type, e.requester,
                   e.risk_level, e.end_date
            FROM alerts a
            JOIN exceptions e ON a.exception_id = e.exception_id
            WHERE a.is_resolved = ?
        """
        params = [1 if is_resolved else 0]
        
        if severity:
            query += " AND a.severity = ?"
            params.append(severity)
        if alert_type:
            query += " AND a.alert_type = ?"
            params.append(alert_type)
            
        query += """
            ORDER BY
              CASE a.severity
                WHEN 'CRITICAL' THEN 1
                WHEN 'HIGH' THEN 2
                WHEN 'MEDIUM' THEN 3
                WHEN 'LOW' THEN 4
              END ASC,
              a.created_at DESC
            LIMIT ?
        """
        params.append(limit)
        
        rows = conn.execute(query, params).fetchall()
        alerts = [dict(r) for r in rows]
        
        # Calculate stats
        total = len(alerts)  # Simplified total calculation based on returned limit, typically you'd run a separate COUNT query, but the PDF spec suggests this format. Wait, let's run a separate COUNT query for accurate total.
        
        # Get total for current filters
        count_query = "SELECT COUNT(*), a.severity FROM alerts a WHERE a.is_resolved = ?"
        c_params = [1 if is_resolved else 0]
        if severity:
            count_query += " AND a.severity = ?"
            c_params.append(severity)
        if alert_type:
            count_query += " AND a.alert_type = ?"
            c_params.append(alert_type)
            
        count_query_full = f"SELECT severity, COUNT(*) as cnt FROM ({count_query}) AS sub GROUP BY severity" 
        # Actually it's easier to just run the COUNT query grouping by severity
        group_query = "SELECT a.severity, COUNT(*) as cnt FROM alerts a WHERE a.is_resolved = ?"
        g_params = [1 if is_resolved else 0]
        if severity:
            group_query += " AND a.severity = ?"
            g_params.append(severity)
        if alert_type:
            group_query += " AND a.alert_type = ?"
            g_params.append(alert_type)
        group_query += " GROUP BY a.severity"
        
        g_rows = conn.execute(group_query, g_params).fetchall()
        
        by_severity = {"CRITICAL": 0, "HIGH": 0, "MEDIUM": 0, "LOW": 0}
        total_count = 0
        for r in g_rows:
            by_severity[r["severity"]] = r["cnt"]
            total_count += r["cnt"]
            
        return {
            "total": total_count,
            "by_severity": by_severity,
            "alerts": alerts
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        if db:
            db.close()

@app.post("/alerts/run-checks")
def run_alert_checks():
    """Trigger the alert engine on demand."""
    db = None
    try:
        db = get_db()
        engine = AlertEngine(db)
        summary = engine.run_all_checks()
        return summary
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        if db:
            db.close()

@app.post("/alerts/{alert_id}/resolve")
def resolve_alert(alert_id: int, request: ResolveAlertRequest):
    """Mark an alert as resolved."""
    db = None
    try:
        db = get_db()
        conn = db.get_connection()
        
        # Check if exists
        row = conn.execute("SELECT id FROM alerts WHERE id = ?", (alert_id,)).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail=f"Alert {alert_id} not found")
            
        conn.execute("""
            UPDATE alerts SET
              is_resolved = 1,
              resolved_at = datetime('now')
            WHERE id = ?
        """, (alert_id,))
        conn.commit()
        
        return {
            "alert_id": alert_id,
            "resolved": True,
            "resolved_by": request.resolved_by
        }
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        if db:
            db.close()

# ==============================================================
# SECTION 5 — /risk routes
# ==============================================================

@app.get("/risk/leaderboard")
def get_risk_leaderboard(limit: int = 20, risk_band: Optional[str] = None):
    """Return top exceptions ranked by risk score."""
    db = None
    try:
        db = get_db()
        conn = db.get_connection()
        
        
        query = """
            SELECT e.exception_id, e.type, e.requester, e.approver,
                   e.status, e.risk_level, e.start_date, e.end_date,
                   e.age_days, e.is_overdue, e.justification,
                   r.base_score, r.duration_multiplier,
                   r.accumulation_bonus, r.final_score,
                   r.anomaly_type, r.severity,
                   r.llm_narrative, r.llm_recommendation
            FROM exceptions e
            JOIN risk_scores r ON e.exception_id = r.exception_id
        """
        params = []
        if risk_band:
            query += " WHERE e.risk_level = ?"
            params.append(risk_band)
            
        query += " ORDER BY r.final_score DESC LIMIT ?"
        params.append(limit)
        
        rows = conn.execute(query, params).fetchall()
        leaderboard = [dict(r) for r in rows]
        
        # Calculate distribution for the entire set (or filtered set)
        dist_query = """
            SELECT risk_level, COUNT(*) as cnt
            FROM exceptions
            WHERE status = 'ACTIVE'
        """
        if risk_band:
             dist_query += " AND risk_level = ?"
        dist_query += " GROUP BY risk_level"
        
        dist_params = [risk_band] if risk_band else []
        dist_rows = conn.execute(dist_query, dist_params).fetchall()
        
        score_distribution = {"CRITICAL": 0, "HIGH": 0, "MEDIUM": 0, "LOW": 0}
        for dr in dist_rows:
            if dr["risk_level"] in score_distribution:
                score_distribution[dr["risk_level"]] = dr["cnt"]
                
        # Top Risk Owners
        owners_query = """
            SELECT e.requester, COUNT(*) as active_exceptions,
                   AVG(r.final_score) as avg_score,
                   SUM(CASE WHEN e.risk_level = 'CRITICAL' THEN 1 ELSE 0 END) as critical_count
            FROM exceptions e
            JOIN risk_scores r ON e.exception_id = r.exception_id
            WHERE e.status = 'ACTIVE'
            GROUP BY e.requester
            ORDER BY avg_score DESC
            LIMIT 10
        """
        owners_rows = conn.execute(owners_query).fetchall()
        top_owners = [dict(row) for row in owners_rows]
                
        return {
            "leaderboard": leaderboard,
            "score_distribution": score_distribution,
            "top_owners": top_owners
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        if db:
            db.close()

@app.get("/risk/heatmap")
def get_risk_heatmap():
    """Returns data for the risk heatmap chart."""
    db = None
    try:
        db = get_db()
        conn = db.get_connection()
        
        
        query = """
            SELECT e.type, e.risk_level, COUNT(*) as count,
                   AVG(r.final_score) as avg_score
            FROM exceptions e
            JOIN risk_scores r ON e.exception_id = r.exception_id
            WHERE e.status = 'ACTIVE'
            GROUP BY e.type, e.risk_level
        """
        rows = conn.execute(query).fetchall()
        raw = [dict(r) for r in rows]
        
        import config
        x_labels = config.RISK_LEVELS
        y_labels = config.EXCEPTION_TYPES
                    
        # Initialize matrices
        values = [[0 for _ in x_labels] for _ in y_labels]
        avg_scores = [[0.0 for _ in x_labels] for _ in y_labels]
        
        for r in raw:
            try:
                x_idx = x_labels.index(r["risk_level"])
                y_idx = y_labels.index(r["type"])
                values[y_idx][x_idx] = r["count"]
                avg_scores[y_idx][x_idx] = float(r["avg_score"] or 0.0)
            except ValueError:
                # Ignore types or risk levels not in our lists
                pass
                
        return {
            "x_labels": x_labels,
            "y_labels": y_labels,
            "values": values,
            "avg_scores": avg_scores,
            "raw": raw
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        if db:
            db.close()

@app.get("/risk/portfolio-summary")
def get_portfolio_summary():
    """Return high level KPI summary."""
    db = None
    try:
        db = get_db()
        manager = LifecycleManager(db)
        summary = manager.get_portfolio_summary()
        
        conn = db.get_connection()
        renewed_count = conn.execute("""
            SELECT COUNT(*) FROM exceptions
            WHERE renewal_count > 0
        """).fetchone()[0]

        revoked_count = conn.execute("""
            SELECT COUNT(*) FROM exceptions
            WHERE status = 'REVOKED'
        """).fetchone()[0]

        total_closed = renewed_count + revoked_count
        renewal_rate = round(
            (renewed_count / total_closed * 100)
            if total_closed > 0 else 0,
            1
        )

        never_renewed = conn.execute("""
            SELECT COUNT(*) FROM exceptions
            WHERE renewal_count = 0
              AND status = 'ACTIVE'
              AND age_days > 90
        """).fetchone()[0]

        creep_query = """
            SELECT month,
                   SUM(created) as created_count,
                   SUM(expired) as expired_count,
                   SUM(renewed) as renewed_count
            FROM (
                SELECT strftime('%Y-%m', start_date) as month, 1 as created, 0 as expired, 0 as renewed
                FROM exceptions
                UNION ALL
                SELECT strftime('%Y-%m', end_date) as month, 0 as created, 1 as expired, 0 as renewed
                FROM exceptions
                WHERE status = 'EXPIRED'
                UNION ALL
                SELECT strftime('%Y-%m', start_date) as month, 0 as created, 0 as expired, renewal_count as renewed
                FROM exceptions
                WHERE renewal_count > 0
            ) as sub
            WHERE month IS NOT NULL
            GROUP BY month
            ORDER BY month ASC
            LIMIT 12
        """
        creep_rows = conn.execute(creep_query).fetchall()
        exception_creep = [dict(r) for r in creep_rows]

        summary.update({
            "renewal_rate":   renewal_rate,
            "renewed_count":  renewed_count,
            "revoked_count":  revoked_count,
            "never_renewed":  never_renewed,
            "exception_creep": exception_creep,
        })
        return summary
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        if db:
            db.close()

@app.get("/risk/{exception_id}/narrative")
def get_risk_narrative(exception_id: str):
    """Get the LLM narrative for an exception."""
    db = None
    try:
        db = get_db()
        conn = db.get_connection()
        
        
        row = conn.execute("SELECT final_score, llm_narrative, llm_recommendation FROM risk_scores WHERE exception_id = ?", (exception_id,)).fetchone()
        
        if not row:
            raise HTTPException(status_code=404, detail=f"Exception {exception_id} not found or not scored")
            
        narrative = row["llm_narrative"]
        recommendation = row["llm_recommendation"]
        cached = True
        
        if not narrative or narrative == "No narrative generated.":
            # Generate on demand
            generator = LLMNarrativeGenerator(db)
            narrative, recommendation = generator.generate_for_exception(exception_id, row["final_score"])
            cached = False
            
        return {
            "exception_id": exception_id,
            "final_score": row["final_score"],
            "llm_narrative": narrative,
            "llm_recommendation": recommendation,
            "cached": cached
        }
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        if db:
            db.close()

@app.post("/risk/rescore")
def rescore_all():
    """Trigger risk rescale and anomaly detection for all active."""
    db = None
    try:
        db = get_db()
        scorer = RiskScorer(db)
        return scorer.score_all()
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        if db:
            db.close()

# ==============================================================
# SECTION 6 — /reports routes
# ==============================================================

@app.get("/reports/audit-summary")
def get_audit_summary():
    """Returns executive summary for audit reporting."""
    # Semantically clear wrapper around the alert summary
    return get_alert_summary()

@app.get("/reports/download-pdf")
def download_pdf_report():
    """Generate and download the PDF report."""
    db = None
    try:
        from src.pdf_generator import PDFReportGenerator
        db = get_db()
        generator = PDFReportGenerator(db)
        pdf_bytes = bytes(generator.generate_pdf_bytes())
        
        return Response(
            content=pdf_bytes,
            media_type="application/pdf",
            headers={"Content-Disposition": "attachment; filename=\"exception_report.pdf\""}
        )
    except Exception as e:
        import traceback
        with open("fastapi_logs.txt", "a") as f:
            f.write(traceback.format_exc())
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        if db:
            db.close()

@app.get("/reports/expiring")
def get_expiring_exceptions(days: int = 30):
    """Returns exceptions expiring in next N days."""
    db = None
    try:
        db = get_db()
        conn = db.get_connection()
        
        
        ref_date_obj = get_reference_date()
        ref_date = ref_date_obj.isoformat()
        target_date = (ref_date_obj + datetime.timedelta(days=days)).isoformat()
        query = """
            SELECT exception_id, type, requester, approver,
                   start_date, end_date, risk_level,
                   days_to_expiry, risk_score
            FROM exceptions
            WHERE status = 'ACTIVE'
              AND end_date >= ?
              AND end_date <= ?
            ORDER BY end_date ASC
        """
        rows = conn.execute(query, (ref_date, target_date)).fetchall()
        
        return {
            "days_window": days,
            "count": len(rows),
            "exceptions": [dict(r) for r in rows]
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        if db:
            db.close()

@app.get("/reports/overdue")
def get_overdue_exceptions():
    """Returns exceptions expired but still ACTIVE."""
    db = None
    try:
        db = get_db()
        conn = db.get_connection()
        
        
        ref_date = get_reference_date().isoformat()
        query = """
            SELECT e.*, r.final_score, r.llm_recommendation
            FROM exceptions e
            LEFT JOIN risk_scores r ON e.exception_id = r.exception_id
            WHERE e.status = 'ACTIVE'
              AND e.end_date < ?
            ORDER BY e.end_date ASC
        """
        rows = conn.execute(query, (ref_date,)).fetchall()
        
        total_score = sum((r["final_score"] or 0) for r in rows)
        
        return {
            "count": len(rows),
            "total_risk_score": float(total_score),
            "exceptions": [dict(r) for r in rows]
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        if db:
            db.close()

@app.get("/reports/multi-exception-offenders")
def get_multi_exception_offenders(min_exceptions: int = 3):
    """Find requesters with multiple active exceptions."""
    db = None
    try:
        db = get_db()
        analyzer = MultiExceptionAnalyzer(db)
        return analyzer.get_offenders(min_exceptions=min_exceptions)
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        if db:
            db.close()

@app.get("/reports/anomaly-evaluation")
def get_anomaly_evaluation():
    """Returns AnomalyDetector model accuracy against ground truth."""
    db = None
    try:
        db = get_db()
        detector = AnomalyDetector(db)
        return detector.evaluate_against_labels()
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        if db:
            db.close()

# ==============================================================
# SECTION 8 — /tasks and /system routes (Background Jobs)
# ==============================================================

@app.post("/tasks/run-risk-engine")
def trigger_risk_scoring():
    from backend.tasks.risk_tasks import run_risk_scoring
    task = run_risk_scoring.delay()
    return {"task_id": task.id, "status": "Queued"}

@app.post("/tasks/run-alert-engine")
def trigger_alert_scan():
    from backend.tasks.alert_tasks import run_alert_scan
    task = run_alert_scan.delay()
    return {"task_id": task.id, "status": "Queued"}

@app.post("/tasks/run-anomaly-scan")
def trigger_anomaly_scan():
    from backend.tasks.anomaly_tasks import run_anomaly_scan
    task = run_anomaly_scan.delay()
    return {"task_id": task.id, "status": "Queued"}

@app.post("/tasks/run-llm-generation")
def trigger_llm_generation():
    from backend.tasks.llm_tasks import generate_llm_narratives
    task = generate_llm_narratives.delay()
    return {"task_id": task.id, "status": "Queued"}

@app.get("/tasks/{task_id}")
def get_task_status(task_id: str):
    db = None
    try:
        db = get_db()
        conn = db.get_connection()
        
        row = conn.execute("SELECT * FROM task_history WHERE task_id = ?", (task_id,)).fetchone()
        if not row:
            from backend.celery_app import celery_app
            res = celery_app.AsyncResult(task_id)
            return {"task_id": task_id, "status": res.state}
        return dict(row)
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        if db:
            db.close()

@app.get("/system/health")
def get_system_health():
    db = None
    try:
        db = get_db()
        conn = db.get_connection()
        
        
        conn.execute("SELECT 1")
        postgres_ok = True
        
        import redis
        import config
        try:
            r = redis.Redis.from_url(config.REDIS_URL)
            r.ping()
            redis_ok = True
        except:
            redis_ok = False
            
        recent_tasks = conn.execute("SELECT * FROM task_history ORDER BY started_at DESC LIMIT 5").fetchall()
        
        return {
            "postgres_status": "UP" if postgres_ok else "DOWN",
            "redis_status": "UP" if redis_ok else "DOWN",
            "celery_tasks_history": [dict(r) for r in recent_tasks]
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        if db:
            db.close()
