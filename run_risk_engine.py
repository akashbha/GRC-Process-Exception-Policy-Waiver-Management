from src.database import DatabaseManager
from src.risk_engine import (
    RiskScorer,
    MultiExceptionAnalyzer,
    LLMNarrativeGenerator
)
import config

if __name__ == "__main__":
    db = DatabaseManager()

    print("=" * 50)
    print("STEP 4 — Risk Scoring Engine")
    print("=" * 50)

    print("\n[1/3] Scoring all exceptions...")
    scorer = RiskScorer(db)
    score_summary = scorer.score_all()
    print(f"  Done. CRITICAL: {score_summary['by_risk_band']['CRITICAL']}, "
          f"HIGH: {score_summary['by_risk_band']['HIGH']}")

    print("\n[2/3] Multi-exception accumulation analysis...")
    analyzer = MultiExceptionAnalyzer(db)
    offenders = analyzer.get_offenders(min_exceptions=3)
    combos = analyzer.get_dangerous_combos()
    alert_count = analyzer.save_accumulation_alerts()
    print(f"  Offenders (3+ active): {len(offenders)}")
    print(f"  Dangerous combos     : {len(combos)}")
    print(f"  Accumulation alerts  : {alert_count}")

    print("\n[3/3] Generating LLM narratives (top 20 HIGH/CRITICAL)...")
    generator = LLMNarrativeGenerator(db)
    narrative_summary = generator.generate_batch(limit=20)
    print(f"  Generated: {narrative_summary['generated']}")
    print(f"  Failed   : {narrative_summary['failed']}")

    print("\n" + "=" * 50)
    print("Step 4 complete. Ready for Step 5 (Alert System).")
    print("=" * 50)
    db.close()
