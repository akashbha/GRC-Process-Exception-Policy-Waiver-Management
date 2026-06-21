"""
LLM narrative generation for GRC exceptions.
The implementation lives in src/risk_engine.py.
This file re-exports it for convenience.
"""
from src.risk_engine import LLMNarrativeGenerator

__all__ = ["LLMNarrativeGenerator"]
