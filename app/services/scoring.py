"""
Signal aggregation, attribution classification, and confidence scoring.

Implements the formulas from planning.md §7, §8, and §9.

§7  Signal aggregation      — equal-weight average of both signal scores
§8  Attribution thresholds  — likely_ai / uncertain / likely_human
§9  Confidence scoring      — distance × 0.50 + agreement × 0.30
                              + length_factor × 0.20 − disagreement_penalty
"""

from dataclasses import dataclass

# ------------------------------------------------------------------
# §7 — Signal weights
# ------------------------------------------------------------------
_STYLO_WEIGHT = 0.50
_PATTERN_WEIGHT = 0.50

# §9 — Confidence component weights
_DISTANCE_WEIGHT = 0.50
_AGREEMENT_WEIGHT = 0.30
_LENGTH_WEIGHT = 0.20

# §9 — Disagreement penalty (applied when signal difference > 0.30)
_DISAGREEMENT_THRESHOLD = 0.30
_DISAGREEMENT_PENALTY = 0.20

# §9 — Length factor: full weight at 100+ words
_LENGTH_NORMALIZATION = 100

# §8 — Classification thresholds
_LIKELY_AI_MIN = 0.70
_LIKELY_HUMAN_MAX = 0.30


# ------------------------------------------------------------------
# Result type
# ------------------------------------------------------------------
@dataclass
class ScoringResult:
    combined_ai_score: float   # §7 weighted average
    result: str                # §8 likely_ai | uncertain | likely_human
    confidence: float          # §9 final confidence in [0.0, 1.0]
    signal_difference: float   # |stylo - pattern|
    disagreement_penalty: float


# ------------------------------------------------------------------
# Public entry point
# ------------------------------------------------------------------
def compute_scores(
    stylometric_score: float,
    pattern_score: float,
    word_count: int,
) -> ScoringResult:
    """
    Combine two signal scores into an attribution result and confidence.

    Args:
        stylometric_score: ai_likelihood from Signal 1 (stylometric_consistency)
        pattern_score:     ai_likelihood from Signal 2 (pattern_repetition)
        word_count:        total word count of the submitted content

    Returns:
        ScoringResult with combined_ai_score, result, confidence,
        signal_difference, and disagreement_penalty.
    """
    # §7 — Combined AI score
    combined = _STYLO_WEIGHT * stylometric_score + _PATTERN_WEIGHT * pattern_score
    combined = round(max(0.0, min(1.0, combined)), 4)

    # §8 — Classification
    if combined >= _LIKELY_AI_MIN:
        result = "likely_ai"
    elif combined <= _LIKELY_HUMAN_MAX:
        result = "likely_human"
    else:
        result = "uncertain"

    # §9 — Confidence components
    distance_confidence = abs(combined - 0.50) * 2           # [0.0, 1.0]
    signal_difference = abs(stylometric_score - pattern_score)
    signal_agreement = 1.0 - signal_difference               # [0.0, 1.0]
    length_factor = min(word_count / _LENGTH_NORMALIZATION, 1.0)

    penalty = _DISAGREEMENT_PENALTY if signal_difference > _DISAGREEMENT_THRESHOLD else 0.0

    raw_confidence = (
        _DISTANCE_WEIGHT * distance_confidence
        + _AGREEMENT_WEIGHT * signal_agreement
        + _LENGTH_WEIGHT * length_factor
        - penalty
    )

    confidence = round(max(0.0, min(1.0, raw_confidence)), 4)

    return ScoringResult(
        combined_ai_score=combined,
        result=result,
        confidence=confidence,
        signal_difference=round(signal_difference, 4),
        disagreement_penalty=penalty,
    )
