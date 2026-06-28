from fastapi import FastAPI

from app.api.logs import router as logs_router
from app.api.submissions import router as submissions_router

app = FastAPI(
    title="Provenance Guard",
    description=(
        "Attribution analysis system for creative text content. "
        "Analyzes submissions using multiple detection signals and returns "
        "a probabilistic attribution result with a reader-facing transparency label.\n\n"
        "Results are estimates, not proof of authorship. Creators may submit "
        "an appeal if they believe the classification is incorrect."
    ),
    version="0.1.0",
)

app.include_router(submissions_router, prefix="/api/v1")
app.include_router(logs_router, prefix="/api/v1")


@app.get("/health", tags=["Health"], summary="Health check")
def health_check() -> dict:
    return {"status": "ok"}
