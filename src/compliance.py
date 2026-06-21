import json
import os

_COMPLIANCE_MAPPING = None

def get_compliance_mapping():
    """
    Lazy load and cache the compliance mapping from data/compliance_mapping.json.
    """
    global _COMPLIANCE_MAPPING
    if _COMPLIANCE_MAPPING is None:
        file_path = os.path.join(os.path.dirname(__file__), "..", "data", "compliance_mapping.json")
        try:
            with open(file_path, "r") as f:
                _COMPLIANCE_MAPPING = json.load(f)
        except Exception as e:
            print(f"Warning: Could not load compliance mapping from {file_path}: {e}")
            _COMPLIANCE_MAPPING = {}
            
    return _COMPLIANCE_MAPPING
