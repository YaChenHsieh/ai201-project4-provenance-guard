"""
In-memory submission store.

Bridges the gap until M5 (SQLite persistence).  Submissions are saved here
on creation and looked up by the appeals endpoint.  Data does not survive
a server restart — that is acceptable for the current milestone.

Each record shape:
  {
    "submission_id": str,
    "result":        str,       # "likely_ai" | "uncertain" | "likely_human"
    "confidence":    float,
    "ai_likelihood": float,
    "signals":       list[dict],
    "status":        str,       # "analyzed" | "under_review" | "review_completed"
    "has_active_appeal": bool,
  }
"""

from typing import Any, Dict, List, Optional

_store: Dict[str, Dict[str, Any]] = {}


def save_submission(
    *,
    submission_id: str,
    result: str,
    ai_likelihood: float,
    confidence: float,
    signals: List[Dict[str, Any]],
    status: str = "analyzed",
) -> None:
    _store[submission_id] = {
        "submission_id": submission_id,
        "result": result,
        "ai_likelihood": ai_likelihood,
        "confidence": confidence,
        "signals": signals,
        "status": status,
        "has_active_appeal": False,
    }


def get_submission(submission_id: str) -> Optional[Dict[str, Any]]:
    return _store.get(submission_id)


def update_status(submission_id: str, new_status: str) -> bool:
    """Return True if the record existed and was updated, False otherwise."""
    record = _store.get(submission_id)
    if record is None:
        return False
    record["status"] = new_status
    if new_status == "under_review":
        record["has_active_appeal"] = True
    return True
