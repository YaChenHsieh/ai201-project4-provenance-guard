"""
Transparency label selection (planning.md §12 / spec §12).

Label variant is chosen from three options based on the internal result
classification and confidence score:

  likely_ai    — result == "likely_ai"     AND confidence >= 0.75
  likely_human — result == "likely_human"  AND confidence >= 0.75
  uncertain    — everything else (borderline score, low confidence, short
                 content, or signal disagreement)

The exact label texts below are the canonical strings defined in the spec.
They must not be paraphrased or shortened — they are displayed verbatim
to readers and stored in the audit log.
"""

from app.models.responses import TransparencyLabel

# §12 — Confidence threshold for non-uncertain labels
HIGH_CONFIDENCE_THRESHOLD = 0.75

# §12 — Exact label texts (spec §12)
_TEXT_AI = (
    "Possible AI assistance detected: Our automated analysis found strong "
    "signals that AI tools may have been used to create or substantially revise "
    "this content. This result is an estimate, not proof of authorship."
)

_TEXT_HUMAN = (
    "Likely human-created: Our automated analysis found strong signals "
    "consistent with human-written content. This result is an estimate and "
    "does not verify authorship."
)

_TEXT_UNCERTAIN = (
    "Attribution uncertain: Our automated analysis could not confidently "
    "determine whether AI tools were involved. This content should not be "
    "treated as confirmed AI-generated or confirmed human-created."
)


def select_label(result: str, confidence: float) -> TransparencyLabel:
    """
    Map an internal result + confidence score to the reader-facing label.

    Args:
        result:     one of "likely_ai", "likely_human", "uncertain"
        confidence: score in [0.0, 1.0] from the confidence scorer

    Returns:
        TransparencyLabel with variant and exact display text.
    """
    if result == "likely_ai" and confidence >= HIGH_CONFIDENCE_THRESHOLD:
        return TransparencyLabel(variant="likely_ai", text=_TEXT_AI)
    if result == "likely_human" and confidence >= HIGH_CONFIDENCE_THRESHOLD:
        return TransparencyLabel(variant="likely_human", text=_TEXT_HUMAN)
    return TransparencyLabel(variant="uncertain", text=_TEXT_UNCERTAIN)
