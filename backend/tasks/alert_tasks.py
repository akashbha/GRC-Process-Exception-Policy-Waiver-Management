import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "../.."))

from backend.celery_app import celery_app, DBTrackingTask
from src.database import DatabaseManager
from src.alert_system import AlertEngine

@celery_app.task(base=DBTrackingTask, bind=True, name="run_alert_scan")
def run_alert_scan(self):
    db = DatabaseManager()
    engine = AlertEngine(db)
    engine.generate_alerts()
    db.close()
    return "Alert Scan completed successfully"
