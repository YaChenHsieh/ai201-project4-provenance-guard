"""
Signal 1: Stylometric Consistency

Examines statistical writing characteristics to estimate how consistently
structured the text is. Uniform, predictable structure is weakly associated
with AI-generated writing; varied, irregular structure is weakly associated
with human creative writing.

Measurements:
  - average sentence length (words)
  - sentence-length variance
  - lexical diversity (type-token ratio)
  - punctuation density (marks per sentence)
  - paragraph-length consistency (coefficient of variation)
  - abstract/AI-vocabulary density (new)

Each sub-signal is mapped to a 0.0–1.0 score where 1.0 = more AI-like.
The final ai_likelihood is a weighted average of the sub-signals.

Limitations: consistent human writers (formal essays, instructional text,
non-native English) may score high; AI prompted to be irregular may score low.
This signal should never be used in isolation.
"""

import math
import re
from dataclasses import dataclass, field
from typing import Any, Dict, List

# ------------------------------------------------------------------
# Tuning constants
# ------------------------------------------------------------------
_VARIANCE_CAP = 50.0        # sentence-length variance at which AI score → 0
_CV_CAP = 1.5               # paragraph CoV at which AI score → 0
_MIN_SENTENCES_FOR_VARIANCE = 2
_MIN_PARAGRAPHS_FOR_CONSISTENCY = 2
_MIN_WORDS_FOR_ABSTRACTION = 10
_ABSTRACTION_DENSITY_CAP = 0.15   # fraction of abstract words at which score → 1.0

# Vocabulary strongly associated with AI-generated prose: abstract buzzwords,
# hedging amplifiers, and corporate/AI-discourse verbs that rarely appear in
# informal human writing at high density.
_ABSTRACT_AI_WORDS = {
    # AI-typical abstract nouns and concepts
    "paradigm", "framework", "ecosystem", "stakeholder", "stakeholders",
    "implications", "methodology", "dimension", "dimensions",
    "dynamic", "dynamics", "landscape", "trajectory",
    "integration", "collaboration", "transformation", "innovation",
    "sustainability", "implementation", "deployment", "synergy",
    # Formal verbs overrepresented in AI output
    "utilize", "leverage", "optimize", "facilitate", "enhance",
    "ensure", "prioritize", "emphasize", "highlight",
    # AI-favored abstract descriptors
    "transformative", "comprehensive", "robust", "sustainable",
    "scalable", "ethical", "responsible", "innovative",
    "strategic", "multifaceted", "nuanced", "proactive", "holistic",
    "actionable", "impactful",
    # Hedging amplifiers typical in AI prose
    "essentially", "fundamentally", "critically", "significantly",
    # Domain/process nouns common in AI-generated text
    "sector", "sectors", "collaborate", "deploy",
}


# ------------------------------------------------------------------
# Result type
# ------------------------------------------------------------------
@dataclass
class StylometricResult:
    signal_name: str = "stylometric_consistency"
    ai_likelihood: float = 0.0
    details: Dict[str, Any] = field(default_factory=dict)


# ------------------------------------------------------------------
# Text-splitting helpers
# ------------------------------------------------------------------
def _split_sentences(text: str) -> List[str]:
    """Split on sentence-ending punctuation followed by whitespace."""
    parts = re.split(r"(?<=[.!?])\s+", text.strip())
    return [s.strip() for s in parts if s.strip()]


def _split_paragraphs(text: str) -> List[str]:
    """Split on one or more blank lines."""
    parts = re.split(r"\n\s*\n", text.strip())
    return [p.strip() for p in parts if p.strip()]


def _tokenize_words(text: str) -> List[str]:
    """Extract lowercase alphabetic tokens."""
    return re.findall(r"\b[a-zA-Z]+\b", text.lower())


def _count_punctuation(text: str) -> int:
    return sum(1 for ch in text if ch in ".,;:!?-")


# ------------------------------------------------------------------
# Sub-signal scorers (each returns float in [0.0, 1.0])
# ------------------------------------------------------------------
def _sentence_variance_score(sentence_lengths: List[int]) -> float:
    """
    Low variance → uniform sentence structure → more AI-like → score → 1.
    High variance → irregular rhythm → more human-like → score → 0.
    Returns 0.5 when fewer than 2 sentences (insufficient data).
    """
    if len(sentence_lengths) < _MIN_SENTENCES_FOR_VARIANCE:
        return 0.5

    mean = sum(sentence_lengths) / len(sentence_lengths)
    variance = sum((l - mean) ** 2 for l in sentence_lengths) / len(sentence_lengths)
    return max(0.0, min(1.0, 1.0 - variance / _VARIANCE_CAP))


def _lexical_diversity_score(words: List[str]) -> float:
    """
    Low type-token ratio → repetitive vocabulary → more AI-like → score → 1.
    High TTR → rich vocabulary → more human-like → score → 0.
    Returns 0.5 on empty input.
    """
    if not words:
        return 0.5
    ttr = len(set(words)) / len(words)
    return max(0.0, min(1.0, 1.0 - ttr))


def _abstraction_score(words: List[str]) -> float:
    """
    Density of abstract, formal, or AI-typical vocabulary relative to total words.
    High density → more AI-like → score → 1.
    Returns 0.5 on very short text (< 10 words) — insufficient data.
    """
    if len(words) < _MIN_WORDS_FOR_ABSTRACTION:
        return 0.5
    abstract_count = sum(1 for w in words if w in _ABSTRACT_AI_WORDS)
    density = abstract_count / len(words)
    return round(min(1.0, density / _ABSTRACTION_DENSITY_CAP), 4)


def _paragraph_consistency_score(paragraphs: List[str]) -> float:
    """
    Low coefficient of variation in paragraph word-counts → uniform structure
    → more AI-like → score → 1.
    Returns 0.5 when fewer than 2 paragraphs (insufficient data).
    """
    if len(paragraphs) < _MIN_PARAGRAPHS_FOR_CONSISTENCY:
        return 0.5

    lengths = [len(_tokenize_words(p)) for p in paragraphs]
    mean = sum(lengths) / len(lengths)
    if mean == 0:
        return 0.5

    variance = sum((l - mean) ** 2 for l in lengths) / len(lengths)
    cv = math.sqrt(variance) / mean
    return max(0.0, min(1.0, 1.0 - cv / _CV_CAP))


# ------------------------------------------------------------------
# Public entry point
# ------------------------------------------------------------------
def analyze_stylometric_consistency(text: str) -> StylometricResult:
    """
    Analyze the stylometric consistency of `text`.

    Returns a StylometricResult with:
      - ai_likelihood in [0.0, 1.0]  (higher = more AI-like structure)
      - details dict with the raw measurements

    Edge cases:
      - Text shorter than 2 sentences: variance sub-signal is neutral (0.5).
      - Single paragraph: consistency sub-signal is neutral (0.5).
      - Very short text: word count is low; confidence will be penalized
        by the confidence scorer using the word_count detail.
    """
    sentences = _split_sentences(text)
    words = _tokenize_words(text)
    paragraphs = _split_paragraphs(text)

    # --- raw measurements ---
    sentence_lengths = [len(_tokenize_words(s)) for s in sentences]

    avg_sentence_length = (
        round(sum(sentence_lengths) / len(sentence_lengths), 2)
        if sentence_lengths
        else 0.0
    )

    raw_variance = (
        round(
            sum((l - avg_sentence_length) ** 2 for l in sentence_lengths)
            / len(sentence_lengths),
            2,
        )
        if len(sentence_lengths) >= _MIN_SENTENCES_FOR_VARIANCE
        else 0.0
    )

    ttr = round(len(set(words)) / len(words), 4) if words else 0.0

    punct_count = _count_punctuation(text)
    punct_per_sentence = (
        round(punct_count / len(sentences), 2) if sentences else 0.0
    )

    para_lengths = [len(_tokenize_words(p)) for p in paragraphs]

    # --- sub-signal scores ---
    var_score = _sentence_variance_score(sentence_lengths)
    div_score = _lexical_diversity_score(words)
    para_score = _paragraph_consistency_score(paragraphs)
    abstract_score = _abstraction_score(words)

    # --- combine ---
    # Abstraction sub-signal takes 20% of the total weight.  The remaining 80%
    # is distributed across the three structural sub-signals in the same ratios
    # as before (variance 40%, diversity 40%, paragraph 20% → scaled to 80%:
    # 32% / 32% / 16%).  When there are too few sentences for a reliable variance
    # score, variance weight shifts to lexical diversity and paragraph consistency.
    if len(sentence_lengths) < _MIN_SENTENCES_FOR_VARIANCE:
        raw_ai = 0.56 * div_score + 0.24 * para_score + 0.20 * abstract_score
    else:
        raw_ai = (
            0.32 * var_score
            + 0.32 * div_score
            + 0.16 * para_score
            + 0.20 * abstract_score
        )

    ai_likelihood = round(max(0.0, min(1.0, raw_ai)), 4)

    return StylometricResult(
        signal_name="stylometric_consistency",
        ai_likelihood=ai_likelihood,
        details={
            "average_sentence_length": avg_sentence_length,
            "sentence_length_variance": raw_variance,
            "lexical_diversity": ttr,
            "punctuation_per_sentence": punct_per_sentence,
            "sentence_count": len(sentences),
            "word_count": len(words),
            "paragraph_count": len(paragraphs),
            "paragraph_lengths": para_lengths,
            "abstract_word_density": round(
                sum(1 for w in words if w in _ABSTRACT_AI_WORDS) / len(words), 4
            ) if words else 0.0,
        },
    )
