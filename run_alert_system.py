"""
run_alert_system.py — Run the full alert system pipeline.

Executes alert engine checks, consolidation, and executive summary.

Usage:
    python run_alert_system.py
"""

import sys
if sys.stdout.encoding != 'utf-8':
    sys.stdout.reconfigure(encoding='utf-8')

from src.database import DatabaseManager
from src.alert_system import (
    AlertEngine,
    AlertConsolidator,
    AlertSummaryReporter
)
import config

if __name__ == "__main__":
    db = DatabaseManager()

    print("=" * 50)
    print("STEP 5 — Alert System")
    print("=" * 50)

    print("\n[1/3] Running all alert checks...")
    engine = AlertEngine(db)
    alert_summary = engine.run_all_checks()

    print("\n[2/3] Consolidating alerts...")
    consolidator = AlertConsolidator(db)
    incidents = consolidator.consolidate_by_exception()
    requester_risk = consolidator.consolidate_by_requester()
    noise_stats = consolidator.get_noise_reduction_stats()

    print(f"\n  Incidents (merged)    : {len(incidents)}")
    print(f"  High-risk requesters  : {len(requester_risk)}")
    print(f"  Noise reduction       : "
          f"{noise_stats['reduction_pct']:.1f}%")

    print("\n[3/3] Generating executive summary...")
    reporter = AlertSummaryReporter(db)
    reporter.print_console_report()

    print("\n" + "=" * 50)
    print("Step 5 complete. Ready for Step 6 (Dashboard).")
    print("=" * 50)

    db.close()
