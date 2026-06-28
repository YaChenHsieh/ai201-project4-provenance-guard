"""
POST /api/v1/submissions/{submission_id}/appeals

Allows a creator to contest an attribution decision.  The endpoint:
  1. Verifies the original submission exists.
  2. Validates the appeal reason is not empty (Pydantic handles this).
  3. Rejects duplicate active appeals (409).
  4. Changes submission status to "under_review".
  5. Writes an appeal_submitted event to the audit log.
  6. Returns the appeal ID and updated status.

Automated reclassification is not included — the appeal marks the case
for human review only.
"""

import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, HTTPException, Request, status

from app.models.requests import AppealRequest
from app.models.responses import AppealResponse
from app.services import store
from app.services.audit import write_appeal_submitted
from app.services.limiter import limiter

router = APIRouter(tags=["Appeals"])

_APPEAL_RECORDED_MESSAGE = (
    "Your appeal has been recorded and the submission is now under review."
)


@router.post(
    "/submissions/{submission_id}/appeals",
    status_code=status.HTTP_201_CREATED,
    response_model=AppealResponse,
    summary="Submit a creator appeal",
    description=(
        "Contest an attribution decision. The system records the appeal reason, "
        "preserves the original result and confidence score, changes the submission "
        "status to under_review, and writes an appeal_submitted audit event. "
        "Automated reclassification is not included in this version."
    ),
    responses={
        404: {"description": "Submission not found"},
        409: {"description": "An active appeal already exists for this submission"},
        422: {"description": "Appeal reason is missing or empty"},
        429: {"description": "Rate limit exceeded"},
    },
)
@limiter.shared_limit("5/hour", scope="appeals")
def create_appeal(request: Request, submission_id: str, body: AppealRequest) -> AppealResponse:
    # Step 1 — verify submission exists
    record = store.get_submission(submission_id)
    if record is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Submission '{submission_id}' not found.",
        )

    # Step 2 — reject if an active appeal already exists
    if record.get("has_active_appeal"):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An active appeal already exists for this submission.",
        )

    # Steps 3–4 — generate IDs, update status
    appeal_id = f"app_{uuid.uuid4().hex[:6]}"
    created_at = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

    store.update_status(submission_id, "under_review")

    # Step 5 — write audit event
    write_appeal_submitted(
        appeal_id=appeal_id,
        submission_id=submission_id,
        original_result=record["result"],
        original_confidence=record["confidence"],
        creator_reason=body.creator_reasoning,
        new_status="under_review",
    )

    # Step 6 — return response
    return AppealResponse(
        appeal_id=appeal_id,
        submission_id=submission_id,
        status="under_review",
        message=_APPEAL_RECORDED_MESSAGE,
        created_at=created_at,
    )
