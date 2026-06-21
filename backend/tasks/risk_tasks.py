import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "../.."))

from backend.celery_app import celery_app, DBTrackingTask
from src.database import DatabaseManager
from src.risk_engine import RiskScorer

@celery_app.task(base=DBTrackingTask, bind=True, name="run_risk_scoring")
def run_risk_scoring(self):
    db = DatabaseManager()
    scorer = RiskScorer(db)
    scorer.score_all()
    db.close()
    return "Risk Scoring completed successfully"
