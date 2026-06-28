"""
Integration tests: all three transparency label variants are reachable
via the POST /api/v1/submissions endpoint.

Each test submits a real text through the full pipeline
(signals → scoring → select_label) and asserts the response's
transparency_label.variant.  Label text is also checked verbatim.

Design rationale for each fixture
──────────────────────────────────
LIKELY_AI_TEXT
  S1 ≈ 0.765: very uniform sentence lengths (variance≈0.21),
              low TTR (0.48 — "the system must" repeated 7×),
              abstract-word density 0.46 >> 0.15 cap → abstract_score=1.0
  S2 ≈ 0.750: 7/10 sentences share "the system must" opening → o_score=1.0,
              3/10 sentences contain transition phrases → t_score=1.0,
              "the system must" 3-gram appears 7× → p_score=1.0
  combined ≈ 0.757, confidence ≈ 0.753 → result=likely_ai, variant=likely_ai

UNCERTAIN_TEXT
  Short (43 words), high TTR, no repeated openings, moderate signals.
  combined ≈ 0.437, confidence ≈ 0.443 < 0.75 → variant=uncertain

LIKELY_HUMAN_TEXT
  Irregular narrative prose: sentence-length variance≈110, TTR≈0.72,
  zero abstract words, zero transitions, no repeated openings.
  combined ≈ 0.085, confidence ≈ 0.865 ≥ 0.75 → result=likely_human,
  variant=likely_human
"""

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.services import store as _store_module

client = TestClient(app)

# ---------------------------------------------------------------------------
# Exact label texts from spec §12 — must match character-for-character
# ---------------------------------------------------------------------------

_LABEL_AI = (
    "Possible AI assistance detected: Our automated analysis found strong "
    "signals that AI tools may have been used to create or substantially revise "
    "this content. This result is an estimate, not proof of authorship."
)
_LABEL_HUMAN = (
    "Likely human-created: Our automated analysis found strong signals "
    "consistent with human-written content. This result is an estimate and "
    "does not verify authorship."
)
_LABEL_UNCERTAIN = (
    "Attribution uncertain: Our automated analysis could not confidently "
    "determine whether AI tools were involved. This content should not be "
    "treated as confirmed AI-generated or confirmed human-created."
)

# ---------------------------------------------------------------------------
# Fixtures — texts designed to hit each variant reliably
# ---------------------------------------------------------------------------

# S1≈0.765, S2≈0.750, combined≈0.757, conf≈0.753 → likely_ai
LIKELY_AI_TEXT = """\
The system must leverage robust methodology to ensure sustainable deployment across all sectors.
The system must facilitate responsible integration and transformation of innovative ethical paradigm.
The system must prioritize comprehensive and scalable implementation to enhance multifaceted synergy.
The system must utilize proactive and actionable frameworks to deploy holistic collaboration outcomes.
The system must essentially collaborate to emphasize ethical optimization of responsible stakeholder strategy.
Furthermore, the system must ensure responsible and sustainable ecosystem management for all stakeholders.
The system must emphasize nuanced and transformative approaches to achieve multifaceted responsible outcomes.
The system must strategically deploy comprehensive collaboration and integration across all dimensions.
Moreover, the system must implement responsible and ethical deployment to ensure sustainable development.
In conclusion, the system must leverage innovation to achieve sustainable ecosystem transformation holistically."""

# S1≈0.448, S2≈0.425, combined≈0.437, conf≈0.443 → uncertain (short, low confidence)
UNCERTAIN_TEXT = """\
Artificial intelligence represents a transformative paradigm shift in modern society.
It is important to note that while the benefits of AI are numerous, it is equally
essential to consider the ethical implications. Furthermore, stakeholders across
various sectors must collaborate to ensure responsible deployment."""

# S1≈0.169, S2≈0.000, combined≈0.085, conf≈0.865 → likely_human
LIKELY_HUMAN_TEXT = """\
Rain hammered the roof all afternoon and Thomas couldn't concentrate.
He wedged a chair against the rattling window and tried to read,
but the dog kept pressing its cold nose into his palm, insistent.
Around four he gave up and made tea, spilling half of it when the lights
blinked off and back in the space of a single shaky breath.
He stood in the sudden quiet, mug in hand, watching the steam curl upward.
Outside a branch scraped the glass, slow and irregular, like something asking.
He didn't answer. He poured the rest of the tea down the drain and went to bed
an hour before it was dark, listening to the rain slow, then stop,
then start again in a different key, softer, almost patient."""

# ---------------------------------------------------------------------------
# Helper
# ---------------------------------------------------------------------------

@pytest.fixture(autouse=True)
def _reset_store():
    _store_module._store.clear()
    yield
    _store_module._store.clear()


def _submit(text: str) -> dict:
    resp = client.post(
        "/api/v1/submissions",
        json={"creator_id": "test-user", "content_type": "blog_post", "content": text},
    )
    assert resp.status_code == 201, resp.text
    return resp.json()


# ===========================================================================
# 1. Each variant is reachable individually
# ===========================================================================

def test_likely_ai_variant_is_reachable():
    body = _submit(LIKELY_AI_TEXT)
    assert body["transparency_label"]["variant"] == "likely_ai", (
        f"Expected likely_ai, got {body['transparency_label']['variant']!r}. "
        f"attribution={body['attribution']}"
    )


def test_likely_human_variant_is_reachable():
    body = _submit(LIKELY_HUMAN_TEXT)
    assert body["transparency_label"]["variant"] == "likely_human", (
        f"Expected likely_human, got {body['transparency_label']['variant']!r}. "
        f"attribution={body['attribution']}"
    )


def test_uncertain_variant_is_reachable():
    body = _submit(UNCERTAIN_TEXT)
    assert body["transparency_label"]["variant"] == "uncertain", (
        f"Expected uncertain, got {body['transparency_label']['variant']!r}. "
        f"attribution={body['attribution']}"
    )


# ===========================================================================
# 2. All three are distinct — not the same label regardless of input
# ===========================================================================

def test_three_distinct_variants_across_three_inputs():
    """
    Core requirement: the label must change based on confidence and result.
    Submitting three deliberately different inputs must yield all three
    distinct variant strings.
    """
    variants = {
        _submit(LIKELY_AI_TEXT)["transparency_label"]["variant"],
        _submit(UNCERTAIN_TEXT)["transparency_label"]["variant"],
        _submit(LIKELY_HUMAN_TEXT)["transparency_label"]["variant"],
    }
    assert variants == {"likely_ai", "likely_human", "uncertain"}, (
        f"Expected all three variants, got: {variants}"
    )


# ===========================================================================
# 3. Exact label text matches spec §12 verbatim
# ===========================================================================

def test_likely_ai_label_text_matches_spec():
    body = _submit(LIKELY_AI_TEXT)
    assert body["transparency_label"]["text"] == _LABEL_AI, (
        f"AI label text does not match spec.\n"
        f"Got: {body['transparency_label']['text']!r}"
    )


def test_likely_human_label_text_matches_spec():
    body = _submit(LIKELY_HUMAN_TEXT)
    assert body["transparency_label"]["text"] == _LABEL_HUMAN, (
        f"Human label text does not match spec.\n"
        f"Got: {body['transparency_label']['text']!r}"
    )


def test_uncertain_label_text_matches_spec():
    body = _submit(UNCERTAIN_TEXT)
    assert body["transparency_label"]["text"] == _LABEL_UNCERTAIN, (
        f"Uncertain label text does not match spec.\n"
        f"Got: {body['transparency_label']['text']!r}"
    )


# ===========================================================================
# 4. Response schema — label fields are present and non-empty
# ===========================================================================

def test_label_response_has_variant_and_text():
    body = _submit(LIKELY_AI_TEXT)
    label = body["transparency_label"]
    assert "variant" in label
    assert "text" in label
    assert label["text"].strip()


def test_label_variant_is_one_of_three_allowed_values():
    allowed = {"likely_ai", "likely_human", "uncertain"}
    for text in [LIKELY_AI_TEXT, UNCERTAIN_TEXT, LIKELY_HUMAN_TEXT]:
        body = _submit(text)
        assert body["transparency_label"]["variant"] in allowed, (
            f"Unexpected variant: {body['transparency_label']['variant']!r}"
        )


# ===========================================================================
# 5. Confidence-gating: likely_ai result with low confidence → uncertain label
# ===========================================================================

def test_low_confidence_ai_result_gets_uncertain_label():
    """
    A short text may produce result=likely_ai but confidence < 0.75.
    The label must fall back to uncertain — not expose a high-confidence label
    when the evidence is weak.
    """
    # Very short, both signals lean AI but word count keeps confidence low
    short_ai = (
        "The system must leverage robust methodology to ensure sustainable deployment. "
        "Furthermore, the system must prioritize ethical and scalable paradigm."
    )
    body = _submit(short_ai)
    attr = body["attribution"]
    label = body["transparency_label"]

    if attr["result"] == "likely_ai" and attr["confidence"] < 0.75:
        assert label["variant"] == "uncertain", (
            f"Low-confidence likely_ai should get uncertain label, "
            f"got {label['variant']!r} (confidence={attr['confidence']})"
        )
    # If confidence happens to be ≥ 0.75 on this text, the test is vacuously
    # satisfied — the gate correctly allowed the specific label through.


# ===========================================================================
# 6. attribution.result and transparency_label.variant can legally disagree
# ===========================================================================

def test_result_and_variant_can_disagree_when_confidence_is_low():
    """
    result is always the direction zone (score lookup).
    variant is gated by confidence >= 0.75.
    When confidence is low, result may say 'likely_human' while
    variant says 'uncertain'.  This is intentional design.
    """
    body = _submit(UNCERTAIN_TEXT)
    attr = body["attribution"]
    label = body["transparency_label"]

    # For the uncertain text, confidence << 0.75, so even if result were
    # directional, the label must be uncertain.
    assert attr["confidence"] < 0.75
    assert label["variant"] == "uncertain"
