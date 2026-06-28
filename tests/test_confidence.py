"""
Tests for the scoring / confidence pipeline (planning.md §7, §8, §9, §12).

Structure:
  1. §7  Signal aggregation        — combined score formula
  2. §8  Attribution classification — three label categories
  3. §9  Confidence components      — distance, agreement, length, penalty
  4. §12 Transparency label selection — confidence threshold gate
  5. End-to-end variation          — distinct inputs → meaningfully different scores
  6. Planning.md worked examples   — Examples A / B / C from §9
"""

import pytest

from app.services.scoring import ScoringResult, compute_scores

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _compute(s1: float, s2: float, words: int = 150) -> ScoringResult:
    """Convenience wrapper with a default word count large enough for full analysis."""
    return compute_scores(stylometric_score=s1, pattern_score=s2, word_count=words)


# ===========================================================================
# 1. §7 — Signal aggregation
# ===========================================================================

def test_combined_score_is_equal_weight_average():
    r = _compute(0.80, 0.40)
    assert r.combined_ai_score == pytest.approx(0.60, abs=1e-4)


def test_combined_score_clamped_to_zero_one():
    r = _compute(0.0, 0.0)
    assert r.combined_ai_score == 0.0
    r2 = _compute(1.0, 1.0)
    assert r2.combined_ai_score == 1.0


def test_combined_score_is_symmetric():
    """Swapping the two signal scores must produce the same combined score."""
    r1 = _compute(0.70, 0.40)
    r2 = _compute(0.40, 0.70)
    assert r1.combined_ai_score == r2.combined_ai_score


# ===========================================================================
# 2. §8 — Attribution classification (three categories)
# ===========================================================================

def test_classification_likely_ai_at_threshold():
    r = _compute(1.0, 0.40)  # combined = 0.70 exactly
    assert r.result == "likely_ai"


def test_classification_likely_ai_above_threshold():
    r = _compute(0.90, 0.80)  # combined = 0.85
    assert r.result == "likely_ai"


def test_classification_likely_human_at_threshold():
    r = _compute(0.0, 0.60)  # combined = 0.30 exactly
    assert r.result == "likely_human"


def test_classification_likely_human_below_threshold():
    r = _compute(0.10, 0.10)  # combined = 0.10
    assert r.result == "likely_human"


def test_classification_uncertain_in_middle_range():
    r = _compute(0.60, 0.40)  # combined = 0.50
    assert r.result == "uncertain"


def test_all_three_categories_are_reachable():
    """All three result strings must be producible by the scorer."""
    results = {
        _compute(0.90, 0.80).result,   # likely_ai
        _compute(0.10, 0.10).result,   # likely_human
        _compute(0.60, 0.40).result,   # uncertain
    }
    assert results == {"likely_ai", "likely_human", "uncertain"}


# ===========================================================================
# 3. §9 — Confidence components
# ===========================================================================

def test_higher_distance_from_center_raises_confidence():
    """Score at 0.90 is further from 0.50 than 0.72 → should yield higher confidence."""
    far = _compute(0.90, 0.90)    # combined 0.90
    near = _compute(0.72, 0.72)   # combined 0.72
    assert far.confidence > near.confidence


def test_signal_agreement_raises_confidence():
    """Two signals that agree should produce higher confidence than two that diverge."""
    agree = _compute(0.80, 0.80)
    disagree = _compute(0.80, 0.40)  # combined the same as 0.60 but different signals
    # Same combined score class, but agree should be more confident
    assert agree.confidence > disagree.confidence


def test_disagreement_penalty_applied_when_diff_exceeds_threshold():
    r = _compute(0.85, 0.40)   # diff = 0.45 > 0.30
    assert r.disagreement_penalty == pytest.approx(0.20)


def test_no_penalty_when_signals_agree_closely():
    r = _compute(0.80, 0.75)   # diff = 0.05
    assert r.disagreement_penalty == 0.0


def test_short_content_reduces_confidence():
    """Very short text (< 30 words) should yield lower confidence than long text."""
    short = compute_scores(stylometric_score=0.80, pattern_score=0.80, word_count=10)
    long_ = compute_scores(stylometric_score=0.80, pattern_score=0.80, word_count=200)
    assert long_.confidence > short.confidence


def test_confidence_is_clamped_to_unit_interval():
    """Confidence must never leave [0.0, 1.0] regardless of inputs."""
    for s1, s2, wc in [
        (0.0, 0.0, 0),
        (1.0, 1.0, 500),
        (0.0, 1.0, 5),
        (0.5, 0.5, 50),
    ]:
        r = compute_scores(s1, s2, wc)
        assert 0.0 <= r.confidence <= 1.0, (
            f"confidence={r.confidence} out of range for s1={s1}, s2={s2}, wc={wc}"
        )


# ===========================================================================
# 4. §12 — Transparency label selection
# ===========================================================================
# The label selector lives in submissions.py but we can validate confidence
# thresholds here by checking when confidence crosses 0.75.

def test_high_agreement_long_text_yields_high_confidence():
    """
    Strongly agreeing signals on a long submission should push confidence above
    the 0.75 threshold needed for a high-confidence label.
    """
    r = compute_scores(stylometric_score=0.94, pattern_score=0.90, word_count=300)
    assert r.confidence >= 0.75, (
        f"Expected confidence ≥ 0.75 for strong agreement, got {r.confidence:.3f}"
    )


def test_signal_disagreement_keeps_confidence_below_threshold():
    """
    When signals strongly disagree (diff > 0.30), confidence should stay below
    0.75 so the transparency label falls back to 'uncertain'.
    planning.md §9 Example B: s1=0.82, s2=0.35, diff=0.47.
    """
    r = compute_scores(stylometric_score=0.82, pattern_score=0.35, word_count=150)
    assert r.confidence < 0.75, (
        f"Disagreeing signals should not reach high-confidence threshold, "
        f"got confidence={r.confidence:.3f}"
    )


def test_short_content_keeps_confidence_below_threshold():
    """
    Very short content should not reach the 0.75 threshold even if both
    signals lean strongly in the same direction.
    planning.md §9 Example C: 'The moon remembers.' — 3 words.
    """
    r = compute_scores(stylometric_score=0.80, pattern_score=0.80, word_count=3)
    assert r.confidence < 0.75, (
        f"Short content must not reach high-confidence threshold, "
        f"got confidence={r.confidence:.3f}"
    )


# ===========================================================================
# 5. End-to-end variation — distinct inputs → meaningfully different outputs
# ===========================================================================

def test_polished_uniform_scores_higher_than_casual_irregular():
    """
    A highly polished, uniform submission should produce a higher combined AI
    score than a casual, irregular one. This validates that the pipeline
    produces meaningful variation across input types.
    """
    # Polished / formulaic — both signals high
    polished = _compute(0.85, 0.80)
    # Casual / irregular — both signals low
    casual = _compute(0.15, 0.10)
    assert polished.combined_ai_score > casual.combined_ai_score
    assert polished.result != casual.result  # must map to different categories


def test_scores_vary_across_five_distinct_inputs():
    """
    Five representative (s1, s2, word_count) combos must produce at least
    three distinct combined_ai_score values. Ensures no degenerate mapping.
    """
    inputs = [
        (0.92, 0.88, 250),   # strong AI
        (0.60, 0.50, 150),   # mild uncertain
        (0.50, 0.45, 150),   # uncertain center
        (0.20, 0.15, 200),   # lean human
        (0.05, 0.05, 300),   # strong human
    ]
    scores = [compute_scores(s1, s2, wc).combined_ai_score for s1, s2, wc in inputs]
    unique = set(scores)
    assert len(unique) >= 3, f"Expected ≥ 3 distinct combined scores, got: {scores}"


def test_results_span_all_three_categories_across_inputs():
    """
    The five inputs above must collectively produce all three result labels.
    """
    inputs = [
        (0.92, 0.88, 250),
        (0.55, 0.48, 150),
        (0.10, 0.05, 200),
    ]
    categories = {compute_scores(s1, s2, wc).result for s1, s2, wc in inputs}
    assert categories == {"likely_ai", "uncertain", "likely_human"}, (
        f"Expected all three categories, got: {categories}"
    )


# ===========================================================================
# 6. planning.md §9 worked examples
# ===========================================================================

def test_example_a_strong_agreement_high_confidence():
    """
    planning.md §9 Example A:
      stylometric=0.94, pattern=0.90 → combined=0.92
      Both signals agree → high confidence expected.
    """
    r = compute_scores(stylometric_score=0.94, pattern_score=0.90, word_count=200)
    assert r.combined_ai_score == pytest.approx(0.92, abs=1e-4)
    assert r.result == "likely_ai"
    # Both signals agree closely, so no penalty
    assert r.disagreement_penalty == 0.0
    # Distance is large, agreement is high, length factor full → should be high
    assert r.confidence >= 0.70


def test_example_b_signal_disagreement_uncertain():
    """
    planning.md §9 Example B:
      stylometric=0.82, pattern=0.35 → combined=0.585
      Signal difference=0.47 > 0.30 → penalty=0.20, result stays uncertain.
    """
    r = compute_scores(stylometric_score=0.82, pattern_score=0.35, word_count=150)
    assert r.combined_ai_score == pytest.approx(0.585, abs=1e-4)
    assert r.result == "uncertain"
    assert r.disagreement_penalty == pytest.approx(0.20)
    # Disagreement penalty must keep confidence below the high-confidence threshold
    assert r.confidence < 0.75


def test_example_c_very_short_content_low_confidence():
    """
    planning.md §9 Example C:
      Content: 'The moon remembers.' — 3 words.
      Even if signals lean AI, length factor is minimal → low confidence.
    """
    r = compute_scores(stylometric_score=0.70, pattern_score=0.70, word_count=3)
    assert r.result == "likely_ai"          # combined=0.70, at the threshold
    # Length factor = 3/100 = 0.03 → drags confidence down significantly
    assert r.confidence < 0.60, (
        f"Short content must not reach moderate confidence, got {r.confidence:.3f}"
    )
