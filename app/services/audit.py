import json
import os
from datetime import datetime, timezone
from typing import Any

_AUDIT_LOG_PATH = os.path.join(
    os.path.dirname(__file__), "..", "..", "data", "audit.jsonl"
)


def _audit_log_path() -> str:
    return os.path.normpath(_AUDIT_LOG_PATH)


def write_attribution_decision(
    *,
    submission_id: str,
    result: str,
    ai_likelihood: float,
    confidence: float,
    signal_difference: float,
    disagreement_penalty: float,
    signals: list[dict[str, Any]],
    status: str,
) -> None:
    entry = {
        "timestamp": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%f")[:-3] + "Z",
        "event_type": "attribution_decision",
        "submission_id": submission_id,
        "result": result,
        "ai_likelihood": ai_likelihood,
        "confidence": confidence,
        "signal_difference": signal_difference,
        "disagreement_penalty": disagreement_penalty,
        "signals": signals,
        "status": status,
    }
    _append(entry)


def write_appeal_submitted(
    *,
    appeal_id: str,
    submission_id: str,
    original_result: str,
    original_confidence: float,
    creator_reason: str,
    new_status: str,
) -> None:
    entry = {
        "timestamp": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%f")[:-3] + "Z",
        "event_type": "appeal_submitted",
        "appeal_id": appeal_id,
        "submission_id": submission_id,
        "original_result": original_result,
        "original_confidence": original_confidence,
        "creator_reason": creator_reason,
        "new_status": new_status,
    }
    _append(entry)


def _append(entry: dict[str, Any]) -> None:
    path = _audit_log_path()
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "a", encoding="utf-8") as f:
        f.write(json.dumps(entry) + "\n")
