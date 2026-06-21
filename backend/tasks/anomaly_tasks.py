import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "../.."))

from backend.celery_app import celery_app, DBTrackingTask
from src.database import DatabaseManager
from src.state_machine import AnomalyDetector

@celery_app.task(base=DBTrackingTask, bind=True, name="run_anomaly_scan")
def run_anomaly_scan(self):
    db = DatabaseManager()
    detector = AnomalyDetector(db)
    detector.detect_and_save()
    db.close()
    return "Anomaly Scan completed successfully"
