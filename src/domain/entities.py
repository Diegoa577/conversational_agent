from __future__ import annotations

from datetime import datetime, timezone
from typing import Any
from uuid import UUID, uuid4

from src.domain.exceptions import ValidationError
from src.domain.value_objects import ProblemCategory, Sentiment, UrgencyLevel


class ConversationFlags:
    def __init__(
        self,
        requires_escalation: bool = False,
        empathy_injected: bool = False,
    ) -> None:
        self.requires_escalation = requires_escalation
        self.empathy_injected = empathy_injected

    def to_dict(self) -> dict[str, Any]:
        return {
            "requires_escalation": self.requires_escalation,
            "empathy_injected": self.empathy_injected,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any] | None) -> "ConversationFlags":
        if not data:
            return cls()
        return cls(
            requires_escalation=bool(data.get("requires_escalation", False)),
            empathy_injected=bool(data.get("empathy_injected", False)),
        )


class Message:
    def __init__(
        self,
        role: str,
        content: str,
        timestamp: datetime | None = None,
        empathy_message: str | None = None,
    ) -> None:
        if role not in {"user", "assistant", "system"}:
            raise ValidationError(
                f"Invalid message role: {role}",
                code="invalid_role",
                params={"role": role},
            )
        if not content or not content.strip():
            raise ValidationError(
                "Message content cannot be empty",
                code="message_empty",
            )
        self.role = role
        self.content = content.strip()
        self.timestamp = timestamp or datetime.now(timezone.utc)
        self.empathy_message = empathy_message

    def to_dict(self) -> dict[str, Any]:
        return {
            "role": self.role,
            "content": self.content,
            "timestamp": self.timestamp.isoformat(),
            "empathy_message": self.empathy_message,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "Message":
        try:
            timestamp = data.get("timestamp")
            if timestamp:
                timestamp = datetime.fromisoformat(timestamp)
            return cls(
                role=data["role"],
                content=data["content"],
                timestamp=timestamp,
                empathy_message=data.get("empathy_message"),
            )
        except (KeyError, ValueError, TypeError) as exc:
            raise ValidationError(
                f"Invalid message data: {exc}",
                code="invalid_message_data",
                params={"error": str(exc)},
            ) from exc


class CustomerIssue:
    def __init__(
        self,
        order_number: str,
        category: ProblemCategory,
        description: str,
        urgency: UrgencyLevel,
    ) -> None:
        self.order_number = self._validate_order_number(order_number)
        self.category = category
        self.description = self._validate_description(description)
        self.urgency = urgency

    @staticmethod
    def _validate_order_number(order_number: str) -> str:
        cleaned = order_number.strip().upper()
        if not cleaned:
            raise ValidationError(
                "Order number cannot be empty",
                code="order_number_empty",
            )
        if len(cleaned) < 4 or not cleaned.isalnum():
            raise ValidationError(
                "Order number must be at least 4 alphanumeric characters",
                code="order_number_min_length",
            )
        return cleaned

    @staticmethod
    def _validate_description(description: str) -> str:
        cleaned = description.strip()
        if len(cleaned) < 10:
            raise ValidationError(
                "Description must be at least 10 characters",
                code="description_min_length",
            )
        return cleaned

    def is_complete(self) -> bool:
        return True

    def missing_fields(self) -> list[str]:
        return []

    def with_urgency(self, urgency: UrgencyLevel) -> "CustomerIssue":
        """Return a copy of this issue with a different urgency level."""
        return CustomerIssue(
            order_number=self.order_number,
            category=self.category,
            description=self.description,
            urgency=urgency,
        )

    def to_dict(self) -> dict[str, Any]:
        return {
            "order_number": self.order_number,
            "category": self.category.value,
            "description": self.description,
            "urgency": self.urgency.value,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "CustomerIssue":
        try:
            return cls(
                order_number=data["order_number"],
                category=ProblemCategory(data["category"]),
                description=data["description"],
                urgency=UrgencyLevel(data["urgency"]),
            )
        except (KeyError, ValueError, TypeError) as exc:
            raise ValidationError(
                f"Invalid customer issue data: {exc}",
                code="invalid_customer_issue_data",
                params={"error": str(exc)},
            ) from exc


class PartialCustomerIssue:
    """A customer issue that may have only some fields collected so far."""

    def __init__(
        self,
        order_number: str | None = None,
        category: ProblemCategory | None = None,
        description: str | None = None,
        urgency: UrgencyLevel | None = None,
    ) -> None:
        self.order_number = self._validate_order_number(order_number)
        self.category = category
        self.description = self._validate_description(description)
        self.urgency = urgency

    @staticmethod
    def _validate_order_number(order_number: str | None) -> str | None:
        if order_number is None:
            return None
        cleaned = order_number.strip().upper()
        if not cleaned:
            return None
        if len(cleaned) < 4 or not cleaned.isalnum():
            raise ValidationError(
                "Order number must be at least 4 alphanumeric characters",
                code="order_number_min_length",
            )
        return cleaned

    @staticmethod
    def _validate_description(description: str | None) -> str | None:
        if description is None:
            return None
        cleaned = description.strip()
        if not cleaned:
            return None
        if len(cleaned) < 10:
            raise ValidationError(
                "Description must be at least 10 characters",
                code="description_min_length",
            )
        return cleaned

    def is_complete(self) -> bool:
        return (
            self.order_number is not None
            and self.category is not None
            and self.description is not None
            and self.urgency is not None
        )

    def missing_fields(self) -> list[str]:
        missing: list[str] = []
        if self.order_number is None:
            missing.append("order_number")
        if self.category is None:
            missing.append("category")
        if self.description is None:
            missing.append("description")
        if self.urgency is None:
            missing.append("urgency")
        return missing

    def to_dict(self) -> dict[str, Any]:
        return {
            "order_number": self.order_number,
            "category": self.category.value if self.category else None,
            "description": self.description,
            "urgency": self.urgency.value if self.urgency else None,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "PartialCustomerIssue":
        try:
            category = data.get("category")
            urgency = data.get("urgency")
            return cls(
                order_number=data.get("order_number"),
                category=ProblemCategory(category) if category else None,
                description=data.get("description"),
                urgency=UrgencyLevel(urgency) if urgency else None,
            )
        except (KeyError, ValueError, TypeError) as exc:
            raise ValidationError(
                f"Invalid partial customer issue data: {exc}",
                code="invalid_partial_customer_issue_data",
                params={"error": str(exc)},
            ) from exc

    def to_complete_issue(self) -> CustomerIssue:
        """Convert to a complete CustomerIssue, raising if any field is missing."""
        if not self.is_complete():
            missing = self.missing_fields()
            raise ValidationError(
                f"Cannot convert partial issue; missing fields: {missing}",
                code="partial_issue_conversion",
                params={"missing_fields": ", ".join(missing)},
            )
        # guarded by is_complete(); asserts help mypy narrow the types
        assert self.order_number is not None
        assert self.category is not None
        assert self.description is not None
        assert self.urgency is not None
        return CustomerIssue(
            order_number=self.order_number,
            category=self.category,
            description=self.description,
            urgency=self.urgency,
        )


class IssueSummary:
    def __init__(self, key_points: list[str], sentiment: str | Sentiment) -> None:
        self.key_points = [p.strip() for p in key_points if p.strip()]
        normalized = str(sentiment).strip().lower()
        if normalized not in {s.value for s in Sentiment}:
            raise ValidationError(
                f"Invalid sentiment: {sentiment}",
                code="invalid_sentiment",
                params={"sentiment": sentiment},
            )
        self.sentiment = normalized

    def to_dict(self) -> dict[str, Any]:
        return {
            "key_points": self.key_points,
            "sentiment": self.sentiment,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "IssueSummary":
        try:
            return cls(
                key_points=data.get("key_points", []),
                sentiment=data.get("sentiment", Sentiment.NEUTRAL.value),
            )
        except (KeyError, ValueError, TypeError) as exc:
            raise ValidationError(
                f"Invalid issue summary data: {exc}",
                code="invalid_issue_summary_data",
                params={"error": str(exc)},
            ) from exc


class Conversation:
    def __init__(
        self,
        conversation_id: UUID | None = None,
        language: str = "en",
        flags: ConversationFlags | None = None,
        version: int = 0,
    ) -> None:
        self.id = conversation_id or uuid4()
        self.messages: list[Message] = []
        self.extracted_issue: CustomerIssue | PartialCustomerIssue | None = None
        self.summary: IssueSummary | None = None
        self.is_complete = False
        self.language = language
        self.flags = flags or ConversationFlags()
        self.created_at = datetime.now(timezone.utc)
        self.updated_at = self.created_at
        self.version = version

    def add_message(
        self, role: str, content: str, empathy_message: str | None = None
    ) -> Message:
        message = Message(role=role, content=content, empathy_message=empathy_message)
        self.messages.append(message)
        self._bump_version()
        self.updated_at = datetime.now(timezone.utc)
        return message

    def update_issue(self, issue: CustomerIssue | PartialCustomerIssue | None) -> None:
        self.extracted_issue = issue
        self._bump_version()
        self.updated_at = datetime.now(timezone.utc)

    def update_summary(self, summary: IssueSummary | None) -> None:
        self.summary = summary
        self._bump_version()
        self.updated_at = datetime.now(timezone.utc)

    def complete(self) -> None:
        if not self.extracted_issue or not self.extracted_issue.is_complete():
            raise ValidationError(
                "Cannot complete a conversation without a complete extracted issue",
                code="complete_requires_issue",
            )
        if not self.summary or not self.summary.key_points:
            raise ValidationError(
                "Cannot complete a conversation without a summary with key points",
                code="complete_requires_summary",
            )
        self.is_complete = True
        self._bump_version()
        self.updated_at = datetime.now(timezone.utc)

    def mark_incomplete(self) -> None:
        self.is_complete = False
        self._bump_version()
        self.updated_at = datetime.now(timezone.utc)

    def set_language(self, language: str) -> None:
        if not language or not language.strip():
            raise ValidationError(
                "Language cannot be empty",
                code="language_empty",
            )
        self.language = language.strip().lower()
        self._bump_version()
        self.updated_at = datetime.now(timezone.utc)

    def update_flags(
        self,
        requires_escalation: bool | None = None,
        empathy_injected: bool | None = None,
    ) -> None:
        if requires_escalation is not None:
            self.flags.requires_escalation = requires_escalation
        if empathy_injected is not None:
            self.flags.empathy_injected = empathy_injected
        self._bump_version()
        self.updated_at = datetime.now(timezone.utc)

    def _bump_version(self) -> None:
        self.version += 1

    def to_dict(self) -> dict[str, Any]:
        issue_data: dict[str, Any] | None = None
        if self.extracted_issue is not None:
            issue_data = self.extracted_issue.to_dict()
            issue_data["is_partial"] = isinstance(
                self.extracted_issue, PartialCustomerIssue
            )
        return {
            "id": str(self.id),
            "messages": [m.to_dict() for m in self.messages],
            "extracted_issue": issue_data,
            "summary": self.summary.to_dict() if self.summary else None,
            "is_complete": self.is_complete,
            "language": self.language,
            "flags": self.flags.to_dict(),
            "created_at": self.created_at.isoformat(),
            "updated_at": self.updated_at.isoformat(),
            "version": self.version,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "Conversation":
        try:
            conversation = cls(
                conversation_id=UUID(data["id"]),
                language=data.get("language", "en"),
                flags=ConversationFlags.from_dict(data.get("flags")),
                version=data.get("version", 0),
            )
            conversation.messages = [
                Message.from_dict(m) for m in data.get("messages", [])
            ]
            issue_data = data.get("extracted_issue")
            if issue_data:
                if issue_data.get("is_partial", False):
                    conversation.extracted_issue = PartialCustomerIssue.from_dict(
                        issue_data
                    )
                else:
                    conversation.extracted_issue = CustomerIssue.from_dict(issue_data)
            summary_data = data.get("summary")
            if summary_data:
                conversation.summary = IssueSummary.from_dict(summary_data)
            conversation.is_complete = data.get("is_complete", False)
            conversation.created_at = datetime.fromisoformat(data["created_at"])
            conversation.updated_at = datetime.fromisoformat(data["updated_at"])
            return conversation
        except (KeyError, ValueError, TypeError) as exc:
            raise ValidationError(
                f"Invalid conversation data: {exc}",
                code="invalid_conversation_data",
                params={"error": str(exc)},
            ) from exc
