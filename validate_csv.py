"""
Run this BEFORE loading data to check if your CSV
is compatible with the system.

Usage:
  python validate_csv.py data/exception_registry.csv
  python validate_csv.py data/exception_labels.csv
"""

import sys, pandas as pd
if hasattr(sys.stdout, 'reconfigure'):
    sys.stdout.reconfigure(encoding='utf-8')
if hasattr(sys.stderr, 'reconfigure'):
    sys.stderr.reconfigure(encoding='utf-8')

sys.path.append('.')
from src.loader import (COLUMN_ALIASES, REQUIRED_COLUMNS,
    STATUS_ALIASES, RISK_LEVEL_ALIASES, TYPE_ALIASES)

def validate_csv(path: str):
    print(f"\n{'='*50}")
    print(f"Validating: {path}")
    print('='*50)

    try:
        df = pd.read_csv(path)
    except Exception as e:
        print(f"ERROR: Cannot read file — {e}")
        return False

    cols = [c.lower().replace(' ','_') for c in df.columns]
    print(f"Rows    : {len(df)}")
    print(f"Columns : {list(df.columns)}")

    # Check required columns
    print("\nColumn check:")
    all_ok = True
    
    is_labels = "labels" in path.lower()
    if is_labels:
        from src.loader import LABELS_COLUMN_ALIASES, LABELS_REQUIRED_COLUMNS
        aliases_dict = LABELS_COLUMN_ALIASES
        required_cols = LABELS_REQUIRED_COLUMNS
    else:
        aliases_dict = COLUMN_ALIASES
        required_cols = REQUIRED_COLUMNS

    for std_name, aliases in aliases_dict.items():
        found = any(a.lower() in cols for a in aliases)
        if std_name in required_cols:
            status = "✓ FOUND" if found else "✗ MISSING"
            if not found:
                all_ok = False
        else:
            status = "✓ found" if found else "~ optional"
        print(f"  {std_name:<20} {status}")

    if not is_labels:
        # Check status values
        status_col = next((c for c in df.columns
            if c.lower() in ['status','exception_status']), None)
        if status_col:
            # Handle float/NaN status values by converting to string
            unique_statuses = df[status_col].dropna().astype(str).str.lower().unique()
            print(f"\nStatus values found: {list(unique_statuses)}")
            unknown = [s for s in unique_statuses
                       if s not in STATUS_ALIASES]
            if unknown:
                print(f"  ⚠ Unknown statuses: {unknown}")
                print("    These will be mapped to PENDING_REVIEW")

        # Check risk level values
        risk_col = next((c for c in df.columns
            if c.lower() in ['risk_level','risk','severity']),
            None)
        if risk_col:
            unique_risks = df[risk_col].dropna().astype(str).str.lower().unique()
            print(f"\nRisk level values: {list(unique_risks)}")
            unknown = [r for r in unique_risks
                       if r not in RISK_LEVEL_ALIASES]
            if unknown:
                print(f"  ⚠ Unknown risk levels: {unknown}")
                print("    These will be mapped to MEDIUM")

    print(f"\n{'='*50}")
    if all_ok:
        print("✓ CSV is compatible. Safe to load.")
    else:
        print("✗ CSV has missing required columns.")
        print("  Check column names and try again.")
    print('='*50)
    return all_ok

if __name__ == "__main__":
    path = sys.argv[1] if len(sys.argv) > 1 \
           else "data/exception_registry.csv"
    validate_csv(path)
