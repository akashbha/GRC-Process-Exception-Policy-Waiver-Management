import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "../.."))

from backend.celery_app import celery_app, DBTrackingTask
from src.database import DatabaseManager
from src.risk_engine import LLMNarrativeGenerator

@celery_app.task(base=DBTrackingTask, bind=True, name="generate_llm_narratives")
def generate_llm_narratives(self):
    db = DatabaseManager()
    generator = LLMNarrativeGenerator(db)
    generator.generate_batch(limit=20)
    db.close()
    return "LLM Generation completed successfully"
