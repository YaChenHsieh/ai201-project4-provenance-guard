"""
Tests for the transparency label generation function (spec §12).

Validates:
  1. All three label variants are reachable.
  2. Each variant's text matches the exact canonical string from the spec.
  3. The confidence threshold gate (0.75) is enforced correctly.
  4. Boundary values at exactly 0.75 and just below (0.749).
  5. The "uncertain" result type always yields the uncertain label regardless
     of confidence (because the score itself is in the borderline zone).
"""

import pytest

from app.services.labels import HIGH_CONFIDENCE_THRESHOLD, select_label

# ---------------------------------------------------------------------------
# Canonical label texts — copied verbatim from spec §12.
# These strings are the ground truth: if the function returns anything
# different, the label is wrong.
# ---------------------------------------------------------------------------

_EXPECTED_AI_TEXT = (
    "Possible AI assistance detected: Our automated analysis found strong "
    "signals that AI tools may have been used to create or substantially revise "
    "this content. This result is an estimate, not proof of authorship."
)

_EXPECTED_HUMAN_TEXT = (
    "Likely human-created: Our automated analysis found strong signals "
    "consistent with human-written content. This result is an estimate and "
    "does not verify authorship."
)

_EXPECTED_UNCERTAIN_TEXT = (
    "Attribution uncertain: Our automated analysis could not confidently "
    "determine whether AI tools were involved. This content should not be "
    "treated as confirmed AI-generated or confirmed human-created."
)


# ===========================================================================
# 1. All three variants are reachable
# ===========================================================================

def test_likely_ai_variant_is_reachable():
    label = select_label("likely_ai", 0.90)
    assert label.variant == "likely_ai"


def test_likely_human_variant_is_reachable():
    label = select_label("likely_human", 0.90)
    assert label.variant == "likely_human"


def test_uncertain_variant_is_reachable():
    label = select_label("uncertain", 0.90)
    assert label.variant == "uncertain"


def test_all_three_variants_are_distinct():
    variants = {
        select_label("likely_ai", 0.90).variant,
        select_label("likely_human", 0.90).variant,
        select_label("uncertain", 0.90).variant,
    }
    assert variants == {"likely_ai", "likely_human", "uncertain"}


# ===========================================================================
# 2. Exact label text matches spec — no paraphrasing allowed
# ===========================================================================

def test_likely_ai_text_matches_spec_exactly():
    label = select_label("likely_ai", 0.90)
    assert label.text == _EXPECTED_AI_TEXT, (
        f"AI label text does not match spec.\n"
        f"Expected: {_EXPECTED_AI_TEXT!r}\n"
        f"Got:      {label.text!r}"
    )


def test_likely_human_text_matches_spec_exactly():
    label = select_label("likely_human", 0.90)
    assert label.text == _EXPECTED_HUMAN_TEXT, (
        f"Human label text does not match spec.\n"
        f"Expected: {_EXPECTED_HUMAN_TEXT!r}\n"
        f"Got:      {label.text!r}"
    )


def test_uncertain_text_matches_spec_exactly():
    label = select_label("uncertain", 0.50)
    assert label.text == _EXPECTED_UNCERTAIN_TEXT, (
        f"Uncertain label text does not match spec.\n"
        f"Expected: {_EXPECTED_UNCERTAIN_TEXT!r}\n"
        f"Got:      {label.text!r}"
    )


# ===========================================================================
# 3. Confidence threshold gate — 0.75 is the boundary
# ===========================================================================

def test_threshold_constant_is_0_75():
    """The spec hard-codes 0.75. Catch any accidental drift."""
    assert HIGH_CONFIDENCE_THRESHOLD == 0.75


def test_confidence_exactly_at_threshold_gives_specific_label():
    """Confidence == 0.75 exactly must unlock the likely_ai / likely_human variants."""
    ai_label = select_label("likely_ai", 0.75)
    human_label = select_label("likely_human", 0.75)
    assert ai_label.variant == "likely_ai"
    assert human_label.variant == "likely_human"


def test_confidence_just_below_threshold_falls_back_to_uncertain():
    """Confidence == 0.749 must NOT unlock specific labels — falls back to uncertain."""
    ai_label = select_label("likely_ai", 0.749)
    human_label = select_label("likely_human", 0.749)
    assert ai_label.variant == "uncertain", (
        f"likely_ai at confidence=0.749 should be 'uncertain', got {ai_label.variant!r}"
    )
    assert human_label.variant == "uncertain", (
        f"likely_human at confidence=0.749 should be 'uncertain', got {human_label.variant!r}"
    )


def test_confidence_zero_always_uncertain():
    assert select_label("likely_ai", 0.0).variant == "uncertain"
    assert select_label("likely_human", 0.0).variant == "uncertain"


def test_confidence_one_unlocks_specific_labels():
    assert select_label("likely_ai", 1.0).variant == "likely_ai"
    assert select_label("likely_human", 1.0).variant == "likely_human"


# ===========================================================================
# 4. "uncertain" result always yields uncertain label (score in middle zone)
# ===========================================================================

def test_uncertain_result_with_high_confidence_is_still_uncertain():
    """
    A score in the 0.31–0.69 range produces result='uncertain'.
    Even if confidence is high, the label must be 'uncertain' because
    the score itself does not support a directional label.
    """
    label = select_label("uncertain", 1.0)
    assert label.variant == "uncertain"
    assert label.text == _EXPECTED_UNCERTAIN_TEXT


def test_uncertain_result_with_low_confidence_is_uncertain():
    label = select_label("uncertain", 0.10)
    assert label.variant == "uncertain"


# ===========================================================================
# 5. Label text is non-empty and does not claim proof of authorship
# ===========================================================================

def test_no_label_text_is_empty():
    for result, conf in [("likely_ai", 0.90), ("likely_human", 0.90), ("uncertain", 0.50)]:
        label = select_label(result, conf)
        assert label.text.strip(), f"Empty label text for result={result!r}, conf={conf}"


def test_labels_describe_estimates_not_proof():
    """
    The spec requires that no label claims proven authorship.
    Each label must contain hedging language: 'estimate' or 'could not confidently'.
    """
    hedges = ["estimate", "could not confidently"]
    for result, conf in [("likely_ai", 0.90), ("likely_human", 0.90), ("uncertain", 0.50)]:
        label = select_label(result, conf)
        assert any(h in label.text for h in hedges), (
            f"Label for result={result!r} lacks required hedge language.\n"
            f"Text: {label.text!r}"
        )
