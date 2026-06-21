import os
import sys
from celery import Celery, Task

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import config
from src.database import DatabaseManager

celery_app = Celery(
    "grc_tasks",
    broker=config.REDIS_URL,
    backend=config.REDIS_URL,
    include=[
        "backend.tasks.risk_tasks",
        "backend.tasks.alert_tasks",
        "backend.tasks.llm_tasks",
        "backend.tasks.anomaly_tasks"
    ]
)

class DBTrackingTask(Task):
    """
    A custom Celery task that logs execution to Postgres task_history.
    """
    def before_start(self, task_id, args, kwargs):
        db = DatabaseManager()
        conn = db.get_connection()
        cur = conn.cursor()
        cur.execute("""
            INSERT INTO task_history (task_id, task_name, status, started_at)
            VALUES (?, ?, ?, CURRENT_TIMESTAMP)
        """, (task_id, self.name, "STARTED"))
        conn.commit()
        db.close()

    def on_success(self, retval, task_id, args, kwargs):
        db = DatabaseManager()
        conn = db.get_connection()
        cur = conn.cursor()
        cur.execute("""
            UPDATE task_history 
            SET status = 'SUCCESS', completed_at = CURRENT_TIMESTAMP,
                duration_seconds = EXTRACT(EPOCH FROM (CURRENT_TIMESTAMP - started_at))
            WHERE task_id = ?
        """, (task_id,))
        conn.commit()
        db.close()

    def on_failure(self, exc, task_id, args, kwargs, einfo):
        db = DatabaseManager()
        conn = db.get_connection()
        cur = conn.cursor()
        cur.execute("""
            UPDATE task_history 
            SET status = 'FAILED', completed_at = CURRENT_TIMESTAMP,
                duration_seconds = EXTRACT(EPOCH FROM (CURRENT_TIMESTAMP - started_at)),
                error_message = ?
            WHERE task_id = ?
        """, (str(exc), task_id))
        conn.commit()
        db.close()
