"""
Rate-limit integration tests (SlowAPI / planning.md §17).

Limits under test:
  Submissions : 10 per minute per IP
  Appeals     : 5 per hour   per IP

Each test starts with a clean counter (conftest.py resets storage before
every test), fires requests up to the limit, then confirms the next one
returns 429 with the expected error body.
"""

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.services import store as _store_module

client = TestClient(app)

# ---------------------------------------------------------------------------
# Shared fixtures / payloads
# ---------------------------------------------------------------------------

_SUBMISSION_PAYLOAD = {
    "creator_id": "rate-test-user",
    "content_type": "blog_post",
    "content": "The quick brown fox jumps over the lazy dog and keeps on running.",
}

_APPEAL_PAYLOAD = {"creator_reasoning": "I wrote this myself."}


@pytest.fixture(autouse=True)
def _reset_store():
    _store_module._store.clear()
    yield
    _store_module._store.clear()


def _make_submission() -> str:
    resp = client.post("/api/v1/submissions", json=_SUBMISSION_PAYLOAD)
    assert resp.status_code == 201, resp.text
    return resp.json()["submission_id"]


# ===========================================================================
# Submission endpoint — 10 per minute
# ===========================================================================

def test_submission_rate_limit_returns_429_after_10_requests():
    """
    The 11th submission within the same minute must return 429.
    """
    for _ in range(10):
        resp = client.post("/api/v1/submissions", json=_SUBMISSION_PAYLOAD)
        assert resp.status_code == 201, f"Expected 201 on request {_+1}, got {resp.status_code}"

    over_limit = client.post("/api/v1/submissions", json=_SUBMISSION_PAYLOAD)
    assert over_limit.status_code == 429


def test_submission_rate_limit_response_body():
    """The 429 response must contain a human-readable error field."""
    for _ in range(10):
        client.post("/api/v1/submissions", json=_SUBMISSION_PAYLOAD)

    resp = client.post("/api/v1/submissions", json=_SUBMISSION_PAYLOAD)
    assert resp.status_code == 429
    body = resp.json()
    # SlowAPI returns {"error": "Rate limit exceeded: ..."} by default
    assert "error" in body or "detail" in body


def test_requests_up_to_limit_all_succeed():
    """Exactly 10 requests must all return 201 — the limit is inclusive."""
    for i in range(10):
        resp = client.post("/api/v1/submissions", json=_SUBMISSION_PAYLOAD)
        assert resp.status_code == 201, f"Request {i+1} of 10 failed: {resp.text}"


# ===========================================================================
# Appeal endpoint — 5 per hour
# ===========================================================================

def _submission_ids(n: int) -> list[str]:
    """Create n independent submissions to appeal against."""
    ids = []
    for _ in range(n):
        resp = client.post("/api/v1/submissions", json=_SUBMISSION_PAYLOAD)
        assert resp.status_code == 201
        ids.append(resp.json()["submission_id"])
    return ids


def test_appeal_rate_limit_returns_429_after_5_requests():
    """
    The 6th appeal within the same hour must return 429.
    Each appeal needs a distinct submission_id to avoid 409 conflicts.
    """
    sids = _submission_ids(6)

    for i in range(5):
        resp = client.post(
            f"/api/v1/submissions/{sids[i]}/appeals",
            json=_APPEAL_PAYLOAD,
        )
        assert resp.status_code == 201, f"Appeal {i+1}: expected 201, got {resp.status_code}"

    over_limit = client.post(
        f"/api/v1/submissions/{sids[5]}/appeals",
        json=_APPEAL_PAYLOAD,
    )
    assert over_limit.status_code == 429


def test_appeal_rate_limit_response_body():
    sids = _submission_ids(6)
    for i in range(5):
        client.post(f"/api/v1/submissions/{sids[i]}/appeals", json=_APPEAL_PAYLOAD)

    resp = client.post(f"/api/v1/submissions/{sids[5]}/appeals", json=_APPEAL_PAYLOAD)
    assert resp.status_code == 429
    body = resp.json()
    assert "error" in body or "detail" in body


def test_five_appeals_all_succeed():
    """Exactly 5 appeals must all return 201."""
    sids = _submission_ids(5)
    for i, sid in enumerate(sids):
        resp = client.post(
            f"/api/v1/submissions/{sid}/appeals",
            json=_APPEAL_PAYLOAD,
        )
        assert resp.status_code == 201, f"Appeal {i+1} of 5 failed: {resp.text}"
