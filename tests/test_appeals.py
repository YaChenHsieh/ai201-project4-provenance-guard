"""
Tests for POST /api/v1/submissions/{submission_id}/appeals (spec §16).

Validates:
  1. Successful appeal — 201, correct response shape, status updated, audit written.
  2. 404 — submission not found.
  3. 409 — duplicate active appeal rejected.
  4. 422 — empty reason rejected by Pydantic.
  5. Audit log entry is written on success.
"""

import json
import os

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.services import store as _store_module

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

client = TestClient(app)

_AUDIT_LOG = os.path.normpath(
    os.path.join(os.path.dirname(__file__), "..", "data", "audit.jsonl")
)

_VALID_SUBMISSION = {
    "creator_id": "test-creator",
    "content_type": "blog_post",
    "content": (
        "Furthermore, it is important to note that the ethical implications "
        "of artificial intelligence are transformative and must be considered. "
        "Stakeholders across various sectors must collaborate to ensure responsible "
        "deployment of these innovative and comprehensive systems."
    ),
}

_VALID_REASON = "I wrote this myself. The formal structure is intentional."


def _make_submission() -> str:
    """POST a submission and return its submission_id."""
    resp = client.post("/api/v1/submissions", json=_VALID_SUBMISSION)
    assert resp.status_code == 201, resp.text
    return resp.json()["submission_id"]


def _last_audit_entry() -> dict:
    """Read the last line of the audit log."""
    with open(_AUDIT_LOG, encoding="utf-8") as f:
        lines = [l.strip() for l in f if l.strip()]
    return json.loads(lines[-1])


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

@pytest.fixture(autouse=True)
def _reset_store():
    """Clear the in-memory store before each test for isolation."""
    _store_module._store.clear()
    yield
    _store_module._store.clear()


# ===========================================================================
# 1. Successful appeal
# ===========================================================================

def test_appeal_returns_201():
    sid = _make_submission()
    resp = client.post(
        f"/api/v1/submissions/{sid}/appeals",
        json={"creator_id": "creator_123", "creator_reasoning": _VALID_REASON},
    )
    assert resp.status_code == 201, resp.text


def test_appeal_response_shape():
    sid = _make_submission()
    resp = client.post(
        f"/api/v1/submissions/{sid}/appeals",
        json={"creator_reasoning": _VALID_REASON},
    )
    body = resp.json()
    assert body["submission_id"] == sid
    assert body["status"] == "under_review"
    assert body["appeal_id"].startswith("app_")
    assert "recorded" in body["message"].lower()
    assert "created_at" in body


def test_appeal_updates_submission_status():
    sid = _make_submission()
    client.post(
        f"/api/v1/submissions/{sid}/appeals",
        json={"creator_reasoning": _VALID_REASON},
    )
    record = _store_module.get_submission(sid)
    assert record is not None
    assert record["status"] == "under_review"


def test_appeal_sets_has_active_appeal_flag():
    sid = _make_submission()
    client.post(
        f"/api/v1/submissions/{sid}/appeals",
        json={"creator_reasoning": _VALID_REASON},
    )
    record = _store_module.get_submission(sid)
    assert record["has_active_appeal"] is True


def test_appeal_creator_id_is_optional():
    """creator_id is not required — appeal with only reason must succeed."""
    sid = _make_submission()
    resp = client.post(
        f"/api/v1/submissions/{sid}/appeals",
        json={"creator_reasoning": _VALID_REASON},
    )
    assert resp.status_code == 201


# ===========================================================================
# 2. Audit log entry written on success
# ===========================================================================

def test_appeal_writes_audit_entry():
    sid = _make_submission()
    client.post(
        f"/api/v1/submissions/{sid}/appeals",
        json={"creator_reasoning": _VALID_REASON},
    )
    entry = _last_audit_entry()
    assert entry["event_type"] == "appeal_submitted"
    assert entry["submission_id"] == sid
    assert entry["new_status"] == "under_review"
    assert entry["creator_reason"] == _VALID_REASON


def test_appeal_audit_preserves_original_result_and_confidence():
    sid = _make_submission()
    record_before = _store_module.get_submission(sid)
    client.post(
        f"/api/v1/submissions/{sid}/appeals",
        json={"creator_reasoning": _VALID_REASON},
    )
    entry = _last_audit_entry()
    assert entry["original_result"] == record_before["result"]
    assert entry["original_confidence"] == pytest.approx(record_before["confidence"])


def test_appeal_audit_entry_has_appeal_id():
    sid = _make_submission()
    resp = client.post(
        f"/api/v1/submissions/{sid}/appeals",
        json={"creator_reasoning": _VALID_REASON},
    )
    appeal_id = resp.json()["appeal_id"]
    entry = _last_audit_entry()
    assert entry["appeal_id"] == appeal_id


# ===========================================================================
# 3. 404 — submission not found
# ===========================================================================

def test_appeal_unknown_submission_returns_404():
    resp = client.post(
        "/api/v1/submissions/sub_doesnotexist/appeals",
        json={"creator_reasoning": _VALID_REASON},
    )
    assert resp.status_code == 404


def test_appeal_404_detail_mentions_submission():
    resp = client.post(
        "/api/v1/submissions/sub_ghost/appeals",
        json={"creator_reasoning": _VALID_REASON},
    )
    assert "sub_ghost" in resp.json()["detail"]


# ===========================================================================
# 4. 409 — duplicate active appeal
# ===========================================================================

def test_duplicate_appeal_returns_409():
    sid = _make_submission()
    client.post(f"/api/v1/submissions/{sid}/appeals", json={"creator_reasoning": _VALID_REASON})
    resp = client.post(f"/api/v1/submissions/{sid}/appeals", json={"creator_reasoning": "Another reason"})
    assert resp.status_code == 409


def test_duplicate_appeal_detail_message():
    sid = _make_submission()
    client.post(f"/api/v1/submissions/{sid}/appeals", json={"creator_reasoning": _VALID_REASON})
    resp = client.post(f"/api/v1/submissions/{sid}/appeals", json={"creator_reasoning": "Again"})
    assert "active appeal" in resp.json()["detail"].lower()


# ===========================================================================
# 5. 422 — empty or missing reason
# ===========================================================================

def test_empty_reason_returns_422():
    sid = _make_submission()
    resp = client.post(
        f"/api/v1/submissions/{sid}/appeals",
        json={"creator_reasoning": ""},
    )
    assert resp.status_code == 422


def test_whitespace_only_reason_returns_422():
    sid = _make_submission()
    resp = client.post(
        f"/api/v1/submissions/{sid}/appeals",
        json={"creator_reasoning": "   "},
    )
    assert resp.status_code == 422


def test_missing_reason_field_returns_422():
    sid = _make_submission()
    resp = client.post(
        f"/api/v1/submissions/{sid}/appeals",
        json={"creator_id": "someone"},
    )
    assert resp.status_code == 422
