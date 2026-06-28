import json
import os

from fastapi import APIRouter
from fastapi.responses import JSONResponse

router = APIRouter(tags=["Audit Log"])

_AUDIT_LOG_PATH = os.path.normpath(
    os.path.join(os.path.dirname(__file__), "..", "..", "data", "audit.jsonl")
)
_MAX_ENTRIES = 100


def get_log() -> list[dict]:
    if not os.path.exists(_AUDIT_LOG_PATH):
        return []
    entries = []
    with open(_AUDIT_LOG_PATH, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                entries.append(json.loads(line))
    return entries[-_MAX_ENTRIES:]


@router.get(
    "/log",
    summary="Retrieve recent audit log entries",
    description="Returns the most recent audit log entries (up to 100).",
)
def read_log() -> JSONResponse:
    return JSONResponse({"entries": get_log()})
