"""
Tests for Signal 1: Stylometric Consistency (planning.md §22.2)

Each test exercises one scenario from the signal-test plan.
The score boundaries used here are intentionally loose — the goal
is directional correctness (uniform > varied), not specific numbers.
"""

import pytest
from app.signals.stylometric import analyze_stylometric_consistency


# ---------------------------------------------------------------------------
# Fixtures: controlled text samples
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
# Basic contract: return shape and bounds
# ---------------------------------------------------------------------------

def test_returns_correct_signal_name():
    result = analyze_stylometric_consistency(UNIFORM_SENTENCES)
    assert result.signal_name == "stylometric_consistency"


def test_ai_likelihood_is_float_in_range():
    for text in [UNIFORM_SENTENCES, VARIED_SENTENCES, SHORT_TEXT, FORMAL_HUMAN]:
        result = analyze_stylometric_consistency(text)
        assert isinstance(result.ai_likelihood, float), f"Expected float for: {text[:40]}"
        assert 0.0 <= result.ai_likelihood <= 1.0, (
            f"Score out of range ({result.ai_likelihood}) for: {text[:40]}"
        )


def test_details_contains_required_keys():
    result = analyze_stylometric_consistency(UNIFORM_SENTENCES)
    required = {
        "average_sentence_length",
        "sentence_length_variance",
        "lexical_diversity",
        "sentence_count",
        "word_count",
    }
    assert required.issubset(result.details.keys()), (
        f"Missing keys: {required - result.details.keys()}"
    )


def test_does_not_crash_on_short_text():
    result = analyze_stylometric_consistency(SHORT_TEXT)
    assert 0.0 <= result.ai_likelihood <= 1.0


# ---------------------------------------------------------------------------
# Directional correctness: uniform > varied
# ---------------------------------------------------------------------------

def test_uniform_sentences_score_higher_than_varied():
    """
    Text with identical-length sentences should score higher (more AI-like)
    than text with wildly different sentence lengths.
    """
    uniform_score = analyze_stylometric_consistency(UNIFORM_SENTENCES).ai_likelihood
    varied_score = analyze_stylometric_consistency(VARIED_SENTENCES).ai_likelihood
    assert uniform_score > varied_score, (
        f"Uniform ({uniform_score:.3f}) should exceed varied ({varied_score:.3f})"
    )


def test_low_lexical_diversity_scores_higher_than_high():
    """
    Repetitive vocabulary (low TTR) should score higher than rich vocabulary.
    """
    low_div_score = analyze_stylometric_consistency(LOW_DIVERSITY).ai_likelihood
    high_div_score = analyze_stylometric_consistency(HIGH_DIVERSITY).ai_likelihood
    assert low_div_score > high_div_score, (
        f"Low-diversity ({low_div_score:.3f}) should exceed high-diversity ({high_div_score:.3f})"
    )


# ---------------------------------------------------------------------------
# Edge cases from planning.md §10 and §22.2
# ---------------------------------------------------------------------------

def test_short_text_has_low_word_count_in_details():
    """Very short content must expose word_count so the M4 confidence scorer
    can apply the length penalty (planning.md §9)."""
    result = analyze_stylometric_consistency(SHORT_TEXT)
    assert result.details["word_count"] < 10


def test_short_text_sentence_variance_is_neutral():
    """A single sentence cannot produce a variance score, so the signal
    must not crash and should remain within the [0, 1] range."""
    result = analyze_stylometric_consistency(SHORT_TEXT)
    assert result.details["sentence_count"] == 1
    assert 0.0 <= result.ai_likelihood <= 1.0


def test_poem_with_intentional_repetition_does_not_hit_maximum():
    """
    False-positive risk (planning.md §11): a poem with repeated line openings
    may have low lexical diversity but should NOT produce a score at the
    top of the range, because its sentence lengths and structure vary.
    The score should stay below 0.85 to leave room for confidence to push
    the final result toward 'uncertain'.
    """
    result = analyze_stylometric_consistency(INTENTIONAL_REPETITION_POEM)
    assert result.ai_likelihood < 0.85, (
        f"Poem with intentional repetition scored too high: {result.ai_likelihood:.3f}. "
        "Risk of false positive — re-check signal weights."
    )


def test_formal_human_writing_not_flagged_as_certainly_ai():
    """
    Formal writing with transition phrases can look AI-like to this signal,
    but confidence should keep the final result uncertain. The raw score
    must remain below 0.90 so confidence can moderate it.
    """
    result = analyze_stylometric_consistency(FORMAL_HUMAN)
    assert result.ai_likelihood < 0.90, (
        f"Formal human writing scored {result.ai_likelihood:.3f} — may produce false positive."
    )
