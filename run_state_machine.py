"""
run_state_machine.py — Run anomaly detection and portfolio analysis.

Executes the rule-based anomaly detector, evaluates against ground truth
labels, and prints a portfolio summary.

Usage:
    python run_state_machine.py
"""

from src.database import DatabaseManager
from src.state_machine import AnomalyDetector, LifecycleManager
import config

if __name__ == "__main__":
    db = DatabaseManager()

    print("Running anomaly detection...")
    detector = AnomalyDetector(db)
    summary = detector.detect_and_save()

    print("\nEvaluating against ground truth labels...")
    metrics = detector.evaluate_against_labels()
    print(f"\nF1 Score      : {metrics['f1']:.3f}")
    print(f"Precision     : {metrics['precision']:.3f}")
    print(f"Recall        : {metrics['recall']:.3f}")
    print(f"Critical catch: {metrics['critical_catch_rate']:.1%}")

    print("\nPortfolio summary...")
    lm = LifecycleManager(db)
    portfolio = lm.get_portfolio_summary()
    print(f"  Total active         : {portfolio['total_active']}")
    print(f"  Expiring in 7 days   : {portfolio['expiring_in_7_days']}")
    print(f"  Overdue not revoked  : {portfolio['overdue_not_revoked']}")
    print("  Critical risk active : {}".format(portfolio['critical_risk_active']))

    print("\nExpiring overdue exceptions...")
    expired_count = lm.expire_overdue_exceptions()
    print(f"  Successfully expired {expired_count} exceptions.")

    db.close()
    print("\nStep 3 complete. Ready for Step 4.")
