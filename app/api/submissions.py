import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, status

from app.models.requests import SubmissionRequest
from app.models.responses import (
    Attribution,
    AttributionResponse,
    SignalOutput,
    TransparencyLabel,
)
from app.services.audit import write_attribution_decision
from app.services.scoring import compute_scores
from app.signals.pattern_repetition import analyze_pattern_repetition
from app.signals.stylometric import analyze_stylometric_consistency

router = APIRouter(tags=["Submissions"])

# §12 — Exact label texts from planning.md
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

# §12 — High-confidence threshold for selecting the ai/human label variants
_HIGH_CONFIDENCE_THRESHOLD = 0.75


def _select_label(result: str, confidence: float) -> TransparencyLabel:
    """
    §12: Select the transparency label variant.
    The ai/human variants require confidence >= 0.75; everything else is uncertain.
    """
    if result == "likely_ai" and confidence >= _HIGH_CONFIDENCE_THRESHOLD:
        return TransparencyLabel(variant="likely_ai", text=_LABEL_AI)
    if result == "likely_human" and confidence >= _HIGH_CONFIDENCE_THRESHOLD:
        return TransparencyLabel(variant="likely_human", text=_LABEL_HUMAN)
    return TransparencyLabel(variant="uncertain", text=_LABEL_UNCERTAIN)


@router.post(
    "/submissions",
    status_code=status.HTTP_201_CREATED,
    response_model=AttributionResponse,
    summary="Submit content for attribution analysis",
    description=(
        "Accepts text-based creative content and runs it through the "
        "multi-signal detection pipeline. Returns a probabilistic attribution "
        "result, a confidence score, individual signal outputs, and a "
        "reader-facing transparency label."
    ),
    responses={
        400: {"description": "Malformed JSON or empty content"},
        401: {"description": "Missing or invalid bearer token"},
        413: {"description": "Content exceeds maximum allowed length"},
        422: {"description": "Required fields missing or fail validation"},
        429: {"description": "Rate limit exceeded"},
        500: {"description": "Unexpected analysis or storage failure"},
        503: {"description": "Attribution pipeline temporarily unavailable"},
    },
)
def create_submission(body: SubmissionRequest) -> AttributionResponse:
    submission_id = f"sub_{uuid.uuid4().hex[:8]}"
    created_at = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

    # --- Signal 1: Stylometric Consistency ---
    stylo = analyze_stylometric_consistency(body.content)

    # --- Signal 2: Pattern and Repetition Analysis ---
    pattern = analyze_pattern_repetition(body.content)

    signals: list[SignalOutput] = [
        SignalOutput(
            name=stylo.signal_name,
            ai_likelihood=stylo.ai_likelihood,
            details=stylo.details,
        ),
        SignalOutput(
            name=pattern.signal_name,
            ai_likelihood=pattern.ai_likelihood,
            details=pattern.details,
        ),
    ]

    # --- §7/§8/§9: Aggregate, classify, and score confidence ---
    word_count = stylo.details.get("word_count", 0)
    scoring = compute_scores(
        stylometric_score=stylo.ai_likelihood,
        pattern_score=pattern.ai_likelihood,
        word_count=word_count,
    )

    # --- §12: Select transparency label ---
    label = _select_label(scoring.result, scoring.confidence)

    # --- Audit log ---
    write_attribution_decision(
        submission_id=submission_id,
        result=scoring.result,
        ai_likelihood=scoring.combined_ai_score,
        confidence=scoring.confidence,
        signal_difference=scoring.signal_difference,
        disagreement_penalty=scoring.disagreement_penalty,
        signals=[
            {"name": s.name, "ai_likelihood": s.ai_likelihood, "details": s.details}
            for s in signals
        ],
        status="analyzed",
    )

    # TODO (M5): persist submission to database

    return AttributionResponse(
        submission_id=submission_id,
        status="analyzed",
        attribution=Attribution(
            result=scoring.result,
            ai_likelihood=scoring.combined_ai_score,
            confidence=scoring.confidence,
        ),
        transparency_label=label,
        signals=signals,
        created_at=created_at,
    )
