from typing import Any, Dict, List, Optional

from pydantic import BaseModel


class Attribution(BaseModel):
    result: str
    ai_likelihood: float
    confidence: float


class TransparencyLabel(BaseModel):
    variant: str
    text: str


class SignalOutput(BaseModel):
    name: str
    ai_likelihood: float
    details: Optional[Dict[str, Any]] = None


class AttributionResponse(BaseModel):
    submission_id: str
    status: str
    attribution: Attribution
    transparency_label: TransparencyLabel
    signals: List[SignalOutput]
    created_at: str


class AppealResponse(BaseModel):
    appeal_id: str
    submission_id: str
    status: str
    message: str
    created_at: str
