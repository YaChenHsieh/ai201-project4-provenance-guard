"""
Tests for Signal 2: Pattern and Repetition Analysis (planning.md §6.2, §22.2)

Structure:
  1. Basic contract  — return shape, type, bounds
  2. Sub-signal isolation — each of the three metrics independently
  3. Directional correctness — formulaic > natural, repetitive > varied
  4. Edge cases from planning.md §10
  5. Cross-signal comparison — same fixtures as test_signals.py,
     side-by-side with Signal 1 to expose agreement and divergence
"""

import pytest

from app.signals.pattern_repetition import analyze_pattern_repetition
from app.signals.stylometric import analyze_stylometric_consistency

# ---------------------------------------------------------------------------
# Shared fixtures — identical to test_signals.py for cross-signal comparison
# ---------------------------------------------------------------------------

UNIFORM_SENTENCES = (
    "The sky is blue today. The cat is very small. The dog is quite large. "
    "The tree is quite tall. The sun is very bright. The moon is quite round."
)

VARIED_SENTENCES = (
    "Deep in the ancient forest, where the moss-covered stones jutted up from "
    "the earth like old forgotten teeth, a girl waited alone in the cold. "
    "She sat. "
    "Outside, far beyond the ridge where the pine trees thinned and the light "
    "came through in long broken shafts, someone was calling her name."
)

HIGH_DIVERSITY = (
    "The astronomer peered through the antiquated telescope, marveling at the "
    "luminescent nebula drifting silently across the obsidian sky. "
    "Extraordinary phenomena unfolded relentlessly, defying conventional expectations."
)

LOW_DIVERSITY = (
    "The cat sat on the mat. The cat sat near the mat. The cat left the mat. "
    "The cat came back to the mat. The mat held the cat again."
)

SHORT_TEXT = "The moon remembers."

FORMAL_HUMAN = (
    "In conclusion, the evidence suggests that the policy is effective. "
    "Furthermore, it is important to note that the data supports this claim. "
    "On the other hand, some limitations must be acknowledged. "
    "Ultimately, the findings are consistent with prior research."
)

INTENTIONAL_REPETITION_POEM = (
    "I remember the field in spring.\n"
    "I remember the light on the water.\n"
    "I remember my mother's voice in the evening.\n"
    "I remember the smell of rain on dry earth.\n"
    "I remember everything and nothing at all."
)

# ---------------------------------------------------------------------------
# Additional fixtures that isolate individual sub-signals
# ---------------------------------------------------------------------------

# Heavy on formulaic transitions only — sentence structure is varied
TRANSITION_HEAVY = (
    "Furthermore, the policy has produced measurable benefits across all sectors. "
    "In conclusion, the data supports immediate implementation of this strategy. "
    "It is important to note that the results exceed prior projections by a wide margin. "
    "On the other hand, some regions have reported unexpected complications. "
    "Ultimately, the findings confirm what earlier studies had already suggested."
)

# Heavy on repeated openings — no transitions, varied vocab
ANAPHORA_TEXT = (
    "She walked through the market every morning before the sun climbed too high. "
    "She walked past the bread stalls and the fishmongers and the cloth sellers. "
    "She walked without looking at anyone, her eyes fixed on the far corner. "
    "She walked the same path she had walked for thirty years. "
    "She walked until her feet remembered without being told."
)

# Heavy on repeated 3-word phrases — filler-style AI output
PHRASE_REPEAT_HEAVY = (
    "The system is designed to handle large volumes of data efficiently. "
    "The system is designed with scalability in mind from the very beginning. "
    "The system is designed to support multiple concurrent users at the same time. "
    "The system is designed to integrate with existing enterprise infrastructure. "
    "The system is designed to provide real-time analytics and reporting capabilities."
)

# Clean natural writing — no transitions, no repeated openings, varied phrases
NATURAL_PROSE = (
    "Rain hammered the roof all afternoon. "
    "Thomas wedged a chair against the rattling window and tried to read, "
    "but the dog kept pressing its cold nose into his palm. "
    "He gave up around four and made tea instead, spilling half of it when "
    "the power blinked off and back on in the space of a single breath."
)


# ===========================================================================
# 1. Basic contract
# ===========================================================================

def test_returns_correct_signal_name():
    result = analyze_pattern_repetition(FORMAL_HUMAN)
    assert result.signal_name == "pattern_repetition"


def test_ai_likelihood_is_float_in_range():
    samples = [
        UNIFORM_SENTENCES, VARIED_SENTENCES, SHORT_TEXT,
        FORMAL_HUMAN, INTENTIONAL_REPETITION_POEM, NATURAL_PROSE,
    ]
    for text in samples:
        result = analyze_pattern_repetition(text)
        assert isinstance(result.ai_likelihood, float), (
            f"Expected float for: {text[:40]!r}"
        )
        assert 0.0 <= result.ai_likelihood <= 1.0, (
            f"Score {result.ai_likelihood} out of range for: {text[:40]!r}"
        )


def test_details_contains_required_keys():
    result = analyze_pattern_repetition(FORMAL_HUMAN)
    required = {
        "formulaic_transition_count",
        "repeated_sentence_openings",
        "repeated_phrase_count",
        "sentence_count",
        "word_count",
    }
    missing = required - result.details.keys()
    assert not missing, f"Missing detail keys: {missing}"


def test_does_not_crash_on_short_text():
    result = analyze_pattern_repetition(SHORT_TEXT)
    assert 0.0 <= result.ai_likelihood <= 1.0


def test_does_not_crash_on_single_word():
    result = analyze_pattern_repetition("Hello.")
    assert 0.0 <= result.ai_likelihood <= 1.0


# ===========================================================================
# 2. Sub-signal isolation — each metric contributes as expected
# ===========================================================================

def test_transition_phrases_detected_in_formal_text():
    """FORMAL_HUMAN contains 4 clear transition phrases; count must be ≥ 3."""
    result = analyze_pattern_repetition(FORMAL_HUMAN)
    assert result.details["formulaic_transition_count"] >= 3, (
        f"Expected ≥3 transitions, got {result.details['formulaic_transition_count']}"
    )


def test_transition_count_is_zero_for_natural_prose():
    """NATURAL_PROSE has no formulaic transitions."""
    result = analyze_pattern_repetition(NATURAL_PROSE)
    assert result.details["formulaic_transition_count"] == 0, (
        f"Expected 0 transitions in natural prose, "
        f"got {result.details['formulaic_transition_count']}"
    )


def test_repeated_openings_detected_in_anaphora():
    """
    ANAPHORA_TEXT starts every sentence with 'She walked' — all 5 sentences
    share the same opening, so repeated_sentence_openings must equal 5.
    """
    result = analyze_pattern_repetition(ANAPHORA_TEXT)
    assert result.details["repeated_sentence_openings"] == 5, (
        f"Expected 5 repeated openings, got {result.details['repeated_sentence_openings']}"
    )


def test_repeated_openings_are_zero_for_varied_prose():
    """VARIED_SENTENCES has no repeated sentence openings."""
    result = analyze_pattern_repetition(VARIED_SENTENCES)
    assert result.details["repeated_sentence_openings"] == 0, (
        f"Expected 0 repeated openings, "
        f"got {result.details['repeated_sentence_openings']}"
    )


def test_phrase_repetition_detected_in_phrase_heavy_text():
    """
    PHRASE_REPEAT_HEAVY repeats 'the system is designed' in every sentence;
    repeated_phrase_count must be at least 1.
    """
    result = analyze_pattern_repetition(PHRASE_REPEAT_HEAVY)
    assert result.details["repeated_phrase_count"] >= 1, (
        f"Expected repeated phrases, got {result.details['repeated_phrase_count']}"
    )


# ===========================================================================
# 3. Directional correctness
# ===========================================================================

def test_formulaic_scores_higher_than_natural():
    """
    TRANSITION_HEAVY is full of formulaic transitions.
    NATURAL_PROSE has none. Transition-heavy must score higher.
    """
    heavy = analyze_pattern_repetition(TRANSITION_HEAVY).ai_likelihood
    natural = analyze_pattern_repetition(NATURAL_PROSE).ai_likelihood
    assert heavy > natural, (
        f"Transition-heavy ({heavy:.3f}) should exceed natural prose ({natural:.3f})"
    )


def test_repeated_opening_text_scores_higher_than_varied():
    """Anaphora (repeated openings) should score higher than varied-structure prose."""
    anaphora = analyze_pattern_repetition(ANAPHORA_TEXT).ai_likelihood
    varied = analyze_pattern_repetition(VARIED_SENTENCES).ai_likelihood
    assert anaphora > varied, (
        f"Anaphora ({anaphora:.3f}) should exceed varied prose ({varied:.3f})"
    )


def test_phrase_repeat_heavy_scores_higher_than_high_diversity():
    """Template-like repeated phrases should score higher than rich-vocabulary prose."""
    repeat = analyze_pattern_repetition(PHRASE_REPEAT_HEAVY).ai_likelihood
    diverse = analyze_pattern_repetition(HIGH_DIVERSITY).ai_likelihood
    assert repeat > diverse, (
        f"Phrase-repeat ({repeat:.3f}) should exceed high-diversity ({diverse:.3f})"
    )


# ===========================================================================
# 4. Edge cases (planning.md §10, §22.2)
# ===========================================================================

def test_short_text_word_count_in_details():
    """word_count must be present and small so the confidence scorer can penalise."""
    result = analyze_pattern_repetition(SHORT_TEXT)
    assert result.details["word_count"] < 10


def test_poem_with_intentional_repetition_does_not_hit_maximum():
    """
    False-positive guard (planning.md §11): the poem has repeated openings
    but should not max out so that confidence can keep the result uncertain.
    The score should stay below 0.85.
    """
    result = analyze_pattern_repetition(INTENTIONAL_REPETITION_POEM)
    assert result.ai_likelihood < 0.85, (
        f"Poem scored {result.ai_likelihood:.3f} — too high, risks false positive. "
        "Check sub-signal weights."
    )


def test_formal_human_writing_is_not_at_maximum():
    """
    Formal writing triggers transitions but not repeated openings or phrases.
    Score must be below 0.90 so confidence has room to moderate the result.
    """
    result = analyze_pattern_repetition(FORMAL_HUMAN)
    assert result.ai_likelihood < 0.90, (
        f"Formal human scored {result.ai_likelihood:.3f} — risk of false positive."
    )


# ===========================================================================
# 5. Cross-signal comparison on shared fixtures
#
# These tests capture where Signal 1 and Signal 2 agree and diverge.
# They encode the expected divergence as documented in the planning.md
# false-positive analysis (§10, §11).
# ===========================================================================

def _scores(text: str) -> tuple[float, float]:
    """Return (stylometric_score, pattern_score) for a text."""
    s1 = analyze_stylometric_consistency(text).ai_likelihood
    s2 = analyze_pattern_repetition(text).ai_likelihood
    return s1, s2


def test_uniform_sentences_signals_diverge():
    """
    UNIFORM_SENTENCES: sentences have identical structure and word counts, but no
    transitions, no repeated openings, and no repeated phrases.

    Signal 1 fires strongly (sentence-length uniformity and low lexical diversity).
    Signal 2 scores zero — it measures formulaic *language* patterns, not structural
    uniformity. This divergence reveals each signal's blind spot: Signal 1 cannot
    distinguish structural uniformity from formulaic language; Signal 2 misses
    content that is uniform but not explicitly repetitive.
    """
    s1, s2 = _scores(UNIFORM_SENTENCES)
    assert s1 > 0.4, f"Signal 1 expected > 0.4 on uniform-structure text, got {s1:.3f}"
    assert s1 > s2, (
        f"Signal 1 ({s1:.3f}) should exceed Signal 2 ({s2:.3f}) on structurally "
        "uniform text with no transitions or repeated patterns."
    )


def test_natural_prose_signals_agree_direction():
    """
    NATURAL_PROSE: varied, informal → both signals should lean human-like (< 0.5).
    """
    s1, s2 = _scores(NATURAL_PROSE)
    assert s1 < 0.5, f"Signal 1 expected < 0.5 on natural prose, got {s1:.3f}"
    assert s2 < 0.5, f"Signal 2 expected < 0.5 on natural prose, got {s2:.3f}"


def test_formal_human_both_signals_fire_signal1_leads():
    """
    FORMAL_HUMAN: short essay with four transition phrases ('In conclusion',
    'Furthermore', 'On the other hand', 'Ultimately') and uniform sentence lengths.

    Both signals lean AI-like, but Signal 1 scores *higher* than Signal 2.
    Signal 2 only fires on transitions (35% of its weight); opening-repeat and
    phrase-repeat sub-signals are zero because every sentence starts differently.
    Signal 1 fires on uniform sentence lengths and moderate lexical repetition.

    This is the §10 Edge Case 2 risk: formal human writing can look AI-like
    to Signal 1 even when Signal 2 provides only partial corroboration.
    A high Signal 1 score combined with a lower Signal 2 score means the
    combined result should stay in the 'uncertain' range.
    """
    s1, s2 = _scores(FORMAL_HUMAN)
    # Both signals detect something (neither is zero on formal writing)
    assert s2 > 0.20, (
        f"Signal 2 ({s2:.3f}) should detect transitions in formal writing."
    )
    assert s1 > s2, (
        f"Signal 1 ({s1:.3f}) should exceed Signal 2 ({s2:.3f}) on formal writing: "
        "sentence-structure uniformity drives Signal 1 higher than transitions alone."
    )


def test_poem_both_signals_fire_for_different_reasons():
    """
    INTENTIONAL_REPETITION_POEM: every line starts with 'I remember' (anaphora).

    Signal 2 correctly detects repeated sentence openings and the repeated
    3-gram 'I remember the'. Signal 1 also scores moderate-to-high because the
    short, uniform line lengths look structurally consistent.

    Both signals fire, both stay below 0.85 (the false-positive guard), and
    neither maxes out — which means combined confidence can keep the result
    in the 'uncertain' range rather than falsely labelling this human poem as
    high-confidence AI (planning.md §11 false-positive scenario).
    """
    s1, s2 = _scores(INTENTIONAL_REPETITION_POEM)
    # Signal 2 must detect the poem's repetition patterns
    assert s2 > 0.4, (
        f"Signal 2 ({s2:.3f}) should detect the anaphora patterns in the poem."
    )
    # Neither signal should max out — room for confidence to stay uncertain
    assert s1 < 0.85, f"Signal 1 ({s1:.3f}) too high — false positive risk."
    assert s2 < 0.85, f"Signal 2 ({s2:.3f}) too high — false positive risk."


def test_low_diversity_text_signal1_higher_than_signal2():
    """
    LOW_DIVERSITY: 'the cat sat on/near/left/came back to the mat' — the vocab
    is highly repetitive (Signal 1's lexical diversity sub-signal fires),
    but the sentences don't use transitions or shared openings (Signal 2 stays low).
    Signal 1 should clearly outrank Signal 2 here.
    """
    s1, s2 = _scores(LOW_DIVERSITY)
    assert s1 > s2, (
        f"Signal 1 ({s1:.3f}) should exceed Signal 2 ({s2:.3f}) on low-diversity text."
    )
