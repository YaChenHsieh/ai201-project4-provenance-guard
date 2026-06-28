"""
Tests for POST /api/v1/submissions (planning.md §22.1)

Covers: valid requests, response shape matching planning.md §13,
validation errors, and signal output included in the response.
"""

import pytest
from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)

VALID_BODY = {
    "creator_id": "creator_test",
    "content_type": "poem",
    "title": "Rain at Midnight",
    "content": (
        "The rain arrived without a warning, tapping softly against the glass "
        "while the city slept beneath the streetlights."
    ),
}


# ---------------------------------------------------------------------------
# Happy path
# ---------------------------------------------------------------------------

def test_valid_submission_returns_201():
    r = client.post("/api/v1/submissions", json=VALID_BODY)
    assert r.status_code == 201


def test_response_contains_required_top_level_fields():
    """Shape matches planning.md §13 response schema."""
    r = client.post("/api/v1/submissions", json=VALID_BODY)
    body = r.json()
    required = {"submission_id", "status", "attribution", "transparency_label", "signals", "created_at"}
    assert required.issubset(body.keys()), f"Missing fields: {required - body.keys()}"


def test_submission_id_has_sub_prefix():
    r = client.post("/api/v1/submissions", json=VALID_BODY)
    assert r.json()["submission_id"].startswith("sub_")


def test_status_is_analyzed():
    r = client.post("/api/v1/submissions", json=VALID_BODY)
    assert r.json()["status"] == "analyzed"


def test_attribution_is_nested_object():
    """attribution must be {result, ai_likelihood, confidence} (planning.md §13)."""
    r = client.post("/api/v1/submissions", json=VALID_BODY)
    attr = r.json()["attribution"]
    assert "result" in attr
    assert "ai_likelihood" in attr
    assert "confidence" in attr


def test_attribution_result_is_valid_value():
    r = client.post("/api/v1/submissions", json=VALID_BODY)
    assert r.json()["attribution"]["result"] in {"likely_ai", "likely_human", "uncertain"}


def test_transparency_label_is_nested_object():
    """transparency_label must be {variant, text} (planning.md §13)."""
    r = client.post("/api/v1/submissions", json=VALID_BODY)
    label = r.json()["transparency_label"]
    assert "variant" in label
    assert "text" in label


def test_transparency_label_text_is_nonempty():
    r = client.post("/api/v1/submissions", json=VALID_BODY)
    assert len(r.json()["transparency_label"]["text"]) > 0


def test_signals_is_array():
    """signals must be a list, not a dict (planning.md §13)."""
    r = client.post("/api/v1/submissions", json=VALID_BODY)
    assert isinstance(r.json()["signals"], list)


def test_signals_contains_stylometric_consistency():
    r = client.post("/api/v1/submissions", json=VALID_BODY)
    names = [s["name"] for s in r.json()["signals"]]
    assert "stylometric_consistency" in names


def test_signal_has_name_and_ai_likelihood():
    """Each signal must have name and ai_likelihood (planning.md §6.1 output format)."""
    r = client.post("/api/v1/submissions", json=VALID_BODY)
    sig = r.json()["signals"][0]
    assert "name" in sig
    assert "ai_likelihood" in sig
    assert 0.0 <= sig["ai_likelihood"] <= 1.0


def test_signal_includes_details():
    r = client.post("/api/v1/submissions", json=VALID_BODY)
    sig = r.json()["signals"][0]
    assert "details" in sig
    assert isinstance(sig["details"], dict)


def test_submission_without_title_is_accepted():
    body = {k: v for k, v in VALID_BODY.items() if k != "title"}
    r = client.post("/api/v1/submissions", json=body)
    assert r.status_code == 201


def test_all_content_types_are_accepted():
    for ct in ["poem", "short_story", "blog_post", "other"]:
        body = {**VALID_BODY, "content_type": ct}
        r = client.post("/api/v1/submissions", json=body)
        assert r.status_code == 201, f"content_type={ct!r} was rejected"


# ---------------------------------------------------------------------------
# Validation errors (planning.md §22.1)
# ---------------------------------------------------------------------------

def test_empty_content_returns_422():
    r = client.post("/api/v1/submissions", json={**VALID_BODY, "content": ""})
    assert r.status_code == 422


def test_whitespace_only_content_returns_422():
    r = client.post("/api/v1/submissions", json={**VALID_BODY, "content": "   \n  "})
    assert r.status_code == 422


def test_content_too_short_returns_422():
    r = client.post("/api/v1/submissions", json={**VALID_BODY, "content": "hi"})
    assert r.status_code == 422


def test_content_too_long_returns_422():
    r = client.post("/api/v1/submissions", json={**VALID_BODY, "content": "a" * 20001})
    assert r.status_code == 422


def test_missing_content_returns_422():
    body = {k: v for k, v in VALID_BODY.items() if k != "content"}
    r = client.post("/api/v1/submissions", json=body)
    assert r.status_code == 422


def test_missing_creator_id_returns_422():
    body = {k: v for k, v in VALID_BODY.items() if k != "creator_id"}
    r = client.post("/api/v1/submissions", json=body)
    assert r.status_code == 422


def test_empty_creator_id_returns_422():
    r = client.post("/api/v1/submissions", json={**VALID_BODY, "creator_id": ""})
    assert r.status_code == 422


def test_invalid_content_type_returns_422():
    r = client.post("/api/v1/submissions", json={**VALID_BODY, "content_type": "essay"})
    assert r.status_code == 422


def test_missing_content_type_returns_422():
    body = {k: v for k, v in VALID_BODY.items() if k != "content_type"}
    r = client.post("/api/v1/submissions", json=body)
    assert r.status_code == 422
