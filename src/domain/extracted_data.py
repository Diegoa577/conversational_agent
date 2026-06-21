from __future__ import annotations

from datetime import datetime, timezone
from typing import Any
from uuid import UUID

from src.domain.entities import CustomerIssue
from src.domain.exceptions import ValidationError
from src.domain.value_objects import Sentiment


class ExtractedData:
    """Structured data extracted from a completed conversation."""

    def __init__(
        self,
        conversation_id: UUID,
        issue: CustomerIssue,
        summary_key_points: list[str],
        sentiment: str | Sentiment,
        extracted_at: datetime | None = None,
    ) -> None:
        self.conversation_id = conversation_id
        self.issue = issue
        self.summary_key_points = [p.strip() for p in summary_key_points if p.strip()]
        normalized = str(sentiment).strip().lower()
        try:
            self.sentiment = Sentiment(normalized)
        except ValueError as exc:
            raise ValidationError(f"Invalid sentiment: {sentiment}") from exc
        self.extracted_at = extracted_at or datetime.now(timezone.utc)

    @property
    def order_number(self) -> str:
        return self.issue.order_number

    @property
    def category(self):
        return self.issue.category

    @property
    def description(self) -> str:
        return self.issue.description

    @property
    def urgency(self):
        return self.issue.urgency

    def to_dict(self) -> dict[str, Any]:
        return {
            "conversation_id": str(self.conversation_id),
            "order_number": self.issue.order_number,
            "category": self.issue.category.value,
            "description": self.issue.description,
            "urgency": self.issue.urgency.value,
            "summary_key_points": self.summary_key_points,
            "sentiment": self.sentiment.value,
            "extracted_at": self.extracted_at.isoformat(),
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "ExtractedData":
        try:
            return cls(
                conversation_id=UUID(data["conversation_id"]),
                issue=CustomerIssue.from_dict(data),
                summary_key_points=data.get("summary_key_points", []),
                sentiment=data.get("sentiment", Sentiment.NEUTRAL.value),
                extracted_at=datetime.fromisoformat(data["extracted_at"]),
            )
        except (KeyError, ValueError, TypeError) as exc:
            raise ValidationError(f"Invalid extracted data: {exc}") from exc
