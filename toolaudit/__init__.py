"""tool-spec-audit: a small linter for LLM tool/function-calling specs."""
from .checks import audit, Finding

__all__ = ["audit", "Finding"]
