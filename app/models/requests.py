from enum import Enum
from typing import Optional

from pydantic import BaseModel, Field, field_validator


class ContentType(str, Enum):
    poem = "poem"
    short_story = "short_story"
    blog_post = "blog_post"
    other = "other"


class SubmissionRequest(BaseModel):
    creator_id: str = Field(
        ...,
        min_length=1,
        description="Unique identifier for the creator submitting the content.",
        examples=["creator_123"],
    )
    content_type: ContentType = Field(
        ...,
        description="Type of submitted text content.",
        examples=["poem"],
    )
    content: str = Field(
        ...,
        description="Full text content to be analyzed for attribution signals.",
        examples=["The rain arrived without a warning, tapping softly against the glass."],
    )
    title: Optional[str] = Field(
        None,
        description="Optional title of the submitted creative work.",
        examples=["Rain at Midnight"],
    )

    @field_validator("content")
    @classmethod
    def validate_content(cls, v: str) -> str:
        stripped = v.strip()
        if len(stripped) < 10:
            raise ValueError("content must be at least 10 characters after stripping whitespace")
        if len(stripped) > 20000:
            raise ValueError("content must not exceed 20,000 characters")
        return stripped

    @field_validator("title")
    @classmethod
    def normalize_title(cls, v: Optional[str]) -> Optional[str]:
        if v is not None:
            stripped = v.strip()
            return stripped if stripped else None
        return None
