import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, Request, status

from app.models.requests import SubmissionRequest
from app.models.responses import (
    Attribution,
    AttributionResponse,
    SignalOutput,
    TransparencyLabel,
)
from app.services.audit import write_attribution_decision
from app.services.labels import select_label
from app.services.limiter import limiter
from app.services.scoring import compute_scores
from app.services import store
from app.signals.pattern_repetition import analyze_pattern_repetition
from app.signals.stylometric import analyze_stylometric_consistency

router = APIRouter(tags=["Submissions"])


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
@limiter.limit("10/minute")
@limiter.limit("100/day")
def create_submission(request: Request, body: SubmissionRequest) -> AttributionResponse:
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
    label = select_label(scoring.result, scoring.confidence)

    # --- Audit log ---
    audit_signals = [
        {"name": s.name, "ai_likelihood": s.ai_likelihood, "details": s.details}
        for s in signals
    ]
    write_attribution_decision(
        submission_id=submission_id,
        result=scoring.result,
        ai_likelihood=scoring.combined_ai_score,
        confidence=scoring.confidence,
        signal_difference=scoring.signal_difference,
        disagreement_penalty=scoring.disagreement_penalty,
        signals=audit_signals,
        status="analyzed",
    )

    # --- Persist to in-memory store (M5: replace with SQLite) ---
    store.save_submission(
        submission_id=submission_id,
        result=scoring.result,
        ai_likelihood=scoring.combined_ai_score,
        confidence=scoring.confidence,
        signals=audit_signals,
        status="analyzed",
    )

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
