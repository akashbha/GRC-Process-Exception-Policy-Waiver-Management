"""
run_setup.py — One-shot setup script for the GRC Exception Manager.

Initialises the database, loads CSV data, and verifies the load.

Usage:
    python run_setup.py
"""

from src.database import DatabaseManager
from src.loader import DataLoader
from src.risk_engine import (
    RiskScorer, MultiExceptionAnalyzer,
    LLMNarrativeGenerator
)
from src.state_machine import AnomalyDetector
from src.alert_system import AlertEngine, AlertConsolidator
import config

if __name__ == "__main__":
    print("Step 1: Initialising database...")
    db = DatabaseManager()
    db.init_db()
    print("  Database and all 5 tables created.")

    print("Step 2: Loading CSV data...")
    loader = DataLoader(db)
    loader.run_all(
        registry_path="data/exception_registry.csv",
        labels_path="data/exception_labels.csv"
    )

    print("Step 3: Verifying load...")
    loader.verify_load()

    print("\n[3/6] Detecting anomalies...")
    detector = AnomalyDetector(db)
    result = detector.detect_and_save()
    print(f"  ✓ Anomalies: {result['anomalies_detected']}")

    print("\n[4/6] Scoring all exceptions...")
    scorer = RiskScorer(db)
    scores = scorer.score_all()
    print(f"  ✓ CRITICAL: {scores['by_risk_band']['CRITICAL']}"
          f" | HIGH: {scores['by_risk_band']['HIGH']}"
          f" | MEDIUM: {scores['by_risk_band']['MEDIUM']}"
          f" | LOW: {scores['by_risk_band']['LOW']}")

    analyzer = MultiExceptionAnalyzer(db)
    analyzer.save_accumulation_alerts()

    print("\n[5/6] Generating Gemini narratives...")
    if config.GEMINI_API_KEY:
        gen = LLMNarrativeGenerator(db)
        r = gen.generate_batch(limit=20)
        print(f"  ✓ Generated: {r['generated']}")
    else:
        print("  ⚠ GEMINI_API_KEY not set — skipping")

    print("\n[6/6] Running alert system...")
    engine = AlertEngine(db)
    alerts = engine.run_all_checks()
    print(f"  ✓ Alerts: {alerts['total_new']}")

    consolidator = AlertConsolidator(db)
    noise = consolidator.get_noise_reduction_stats()
    print(f"  ✓ Noise reduction: {noise['reduction_pct']:.1f}%")

    print("\n" + "="*50)
    print("  ✓ Full pipeline complete.")
    print("  ✓ All exceptions scored.")
    print("  Start servers:")
    print("  uvicorn api.main:app --reload --port 8000")
    print("  cd frontend && npm run dev")
    print("="*50)

    db.close()
