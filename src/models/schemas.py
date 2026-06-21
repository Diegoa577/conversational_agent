from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator

# Imported here to avoid a circular dependency; entities.py does not import schemas.
from src.domain.entities import CustomerIssue, PartialCustomerIssue
from src.domain.value_objects import ProblemCategory, Sentiment, UrgencyLevel
from src.utils.i18n import SUPPORTED_LANGUAGES, build_translated_labels


class CustomerIssueSchema(BaseModel):
    order_number: str = Field(..., min_length=4)
    category: ProblemCategory
    category_label: str | None = None
    description: str = Field(..., min_length=10)
    urgency: UrgencyLevel
    urgency_label: str | None = None

    @field_validator("order_number")
    @classmethod
    def _validate_order_number(cls, value: str) -> str:
        cleaned = value.strip().upper()
        if not cleaned.isalnum():
            raise ValueError("Order number must be alphanumeric.")
        return cleaned


class PartialCustomerIssueSchema(BaseModel):
    order_number: str | None = Field(default=None, min_length=4)
    category: ProblemCategory | None = None
    category_label: str | None = None
    description: str | None = Field(default=None, min_length=10)
    urgency: UrgencyLevel | None = None
    urgency_label: str | None = None

    @field_validator("order_number")
    @classmethod
    def _validate_order_number(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip().upper()
        if not cleaned.isalnum():
            raise ValueError("Order number must be alphanumeric.")
        return cleaned


class IssueSummarySchema(BaseModel):
    key_points: list[str]
    sentiment: Sentiment

    @field_validator("key_points")
    @classmethod
    def _validate_key_points(cls, value: list[str]) -> list[str]:
        cleaned = [p.strip() for p in value if p.strip()]
        if not cleaned:
            raise ValueError("Summary must have at least one key point.")
        return cleaned


class ConversationFlagsSchema(BaseModel):
    requires_escalation: bool
    empathy_injected: bool


class ConversationFlagsUpdateSchema(BaseModel):
    requires_escalation: bool | None = None
    empathy_injected: bool | None = None


class ConversationUpdateRequest(BaseModel):
    language: str | None = Field(
        default=None,
        max_length=10,
        description="Optional ISO 639-1 language code.",
    )
    is_complete: bool | None = Field(
        default=None,
        description="Mark the conversation as complete or reopen it.",
    )
    flags: ConversationFlagsUpdateSchema | None = Field(
        default=None,
        description="Update escalation/empathy flags.",
    )

    @field_validator("language")
    @classmethod
    def _validate_language(cls, value: str | None) -> str | None:
        if value is None:
            return None
        code = value.lower().strip()
        if code not in SUPPORTED_LANGUAGES:
            raise ValueError(
                f"Unsupported language code '{value}'. "
                f"Supported: {', '.join(sorted(SUPPORTED_LANGUAGES))}"
            )
        return code


class MessageSchema(BaseModel):
    role: str = Field(..., pattern="^(user|assistant|system)$")
    content: str = Field(..., min_length=1)
    timestamp: datetime
    empathy_message: str | None = None


class ConversationSchema(BaseModel):
    id: UUID
    messages: list[MessageSchema]
    extracted_issue: CustomerIssueSchema | PartialCustomerIssueSchema | None
    summary: IssueSummarySchema | None
    is_complete: bool
    language: str
    flags: ConversationFlagsSchema
    created_at: datetime
    updated_at: datetime
    version: int = 0


class SendMessageRequest(BaseModel):
    content: str = Field(..., min_length=1, max_length=4000)
    provider: str = Field(
        ...,
        min_length=1,
        description="LLM provider to use for this message (e.g. openai, kimi, gemini).",
    )
    model: str = Field(
        ...,
        min_length=1,
        description="Model identifier to use for this message.",
    )
    language: str | None = Field(
        default=None,
        max_length=10,
        description="Optional ISO 639-1 language code. If omitted, the language is auto-detected from the message.",
    )

    @field_validator("language")
    @classmethod
    def _validate_language(cls, value: str | None) -> str | None:
        if value is None:
            return None
        code = value.lower().strip()
        if code not in SUPPORTED_LANGUAGES:
            raise ValueError(
                f"Unsupported language code '{value}'. "
                f"Supported: {', '.join(sorted(SUPPORTED_LANGUAGES))}"
            )
        return code

    @field_validator("provider")
    @classmethod
    def _validate_provider(cls, value: str) -> str:
        return value.lower().strip()


class ModelOptionSchema(BaseModel):
    id: str
    name: str


class ProviderOptionSchema(BaseModel):
    id: str
    name: str
    models: list[ModelOptionSchema]


class ProviderCatalogResponse(BaseModel):
    providers: list[ProviderOptionSchema]


class SendMessageResponse(BaseModel):
    conversation_id: UUID
    reply: str
    extracted_issue: CustomerIssueSchema | PartialCustomerIssueSchema | None
    missing_fields: list[str]
    summary: IssueSummarySchema | None
    is_complete: bool
    sentiment: Sentiment
    language: str
    requires_escalation: bool
    empathy_message: str | None = None
    provider: str
    model: str

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "conversation_id": "123e4567-e89b-12d3-a456-426614174000",
                "reply": "Thank you. Could you describe the problem?",
                "extracted_issue": None,
                "missing_fields": ["order_number", "category", "description", "urgency"],
                "summary": None,
                "is_complete": False,
                "sentiment": "neutral",
                "language": "en",
                "requires_escalation": False,
                "empathy_message": None,
                "provider": "openai",
                "model": "gpt-4o-mini",
            }
        }
    )


class AudioMessageResponse(SendMessageResponse):
    transcription: str
    reply_audio: str | None = None

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "conversation_id": "123e4567-e89b-12d3-a456-426614174000",
                "reply": "Thank you. Could you describe the problem?",
                "extracted_issue": None,
                "missing_fields": ["order_number", "category", "description", "urgency"],
                "summary": None,
                "is_complete": False,
                "sentiment": "neutral",
                "language": "en",
                "requires_escalation": False,
                "empathy_message": None,
                "provider": "openai",
                "model": "gpt-4o-mini",
                "transcription": "I have a problem with order ABC12345",
                "reply_audio": "<base64-mp3-audio>",
            }
        }
    )


class TranscriptionResponse(BaseModel):
    text: str
    language: str
    confidence: float = Field(..., ge=0.0, le=1.0)


class SynthesisRequest(BaseModel):
    text: str = Field(..., min_length=1, max_length=4000)
    language: str | None = Field(
        default=None,
        max_length=10,
        description="Optional ISO 639-1 language code. Defaults to English.",
    )

    @field_validator("language")
    @classmethod
    def _validate_language(cls, value: str | None) -> str | None:
        if value is None:
            return None
        code = value.lower().strip()
        if code not in SUPPORTED_LANGUAGES:
            raise ValueError(
                f"Unsupported language code '{value}'. "
                f"Supported: {', '.join(sorted(SUPPORTED_LANGUAGES))}"
            )
        return code


def issue_schema_for(
    issue: CustomerIssue | PartialCustomerIssue | None,
    language: str,
) -> CustomerIssueSchema | PartialCustomerIssueSchema | None:
    """Build a CustomerIssue/PartialCustomerIssue schema with translated labels."""
    if issue is None:
        return None

    labels = build_translated_labels(
        category=issue.category,
        urgency=issue.urgency,
        language=language,
    )
    if isinstance(issue, PartialCustomerIssue):
        return PartialCustomerIssueSchema(
            order_number=issue.order_number,
            category=issue.category,
            description=issue.description,
            urgency=issue.urgency,
            category_label=labels["category_label"],
            urgency_label=labels["urgency_label"],
        )
    return CustomerIssueSchema(
        order_number=issue.order_number,
        category=issue.category,
        description=issue.description,
        urgency=issue.urgency,
        category_label=labels["category_label"],
        urgency_label=labels["urgency_label"],
    )


def map_conversation_to_schema(conversation) -> ConversationSchema:
    from src.domain.entities import Conversation

    conv: Conversation = conversation
    return ConversationSchema(
        id=conv.id,
        messages=[MessageSchema(**m.to_dict()) for m in conv.messages],
        extracted_issue=issue_schema_for(conv.extracted_issue, conv.language),
        summary=IssueSummarySchema(**conv.summary.to_dict()) if conv.summary else None,
        is_complete=conv.is_complete,
        language=conv.language,
        flags=ConversationFlagsSchema(**conv.flags.to_dict()),
        created_at=conv.created_at,
        updated_at=conv.updated_at,
        version=conv.version,
    )
