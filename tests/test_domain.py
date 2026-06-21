from uuid import uuid4

import pytest

from src.domain.entities import (
    Conversation,
    CustomerIssue,
    IssueSummary,
    Message,
    PartialCustomerIssue,
)
from src.domain.exceptions import ValidationError
from src.domain.extracted_data import ExtractedData
from src.domain.value_objects import ProblemCategory, Sentiment, UrgencyLevel


class TestMessage:
    def test_valid_message(self):
        msg = Message(role="user", content="Hello")
        assert msg.role == "user"
        assert msg.content == "Hello"

    def test_invalid_role(self):
        with pytest.raises(ValidationError):
            Message(role="bot", content="Hello")

    def test_empty_content(self):
        with pytest.raises(ValidationError):
            Message(role="user", content="   ")

    def test_from_dict_without_timestamp(self):
        msg = Message.from_dict({"role": "user", "content": "Hello"})
        assert msg.role == "user"
        assert msg.content == "Hello"
        assert msg.timestamp is not None

    def test_message_with_empathy_message(self):
        msg = Message(
            role="assistant",
            content="We will fix this right away.",
            empathy_message="I understand this is frustrating.",
        )
        assert msg.empathy_message == "I understand this is frustrating."
        restored = Message.from_dict(msg.to_dict())
        assert restored.empathy_message == msg.empathy_message

    def test_message_without_empathy_message_defaults_to_none(self):
        restored = Message.from_dict(
            {"role": "assistant", "content": "Hello"}
        )
        assert restored.empathy_message is None


class TestCustomerIssue:
    def test_valid_issue(self):
        issue = CustomerIssue(
            order_number="ABC12345",
            category=ProblemCategory.DELIVERY,
            description="My package arrived damaged and late.",
            urgency=UrgencyLevel.HIGH,
        )
        assert issue.order_number == "ABC12345"
        assert issue.category == ProblemCategory.DELIVERY
        assert issue.urgency == UrgencyLevel.HIGH

    def test_order_number_normalized(self):
        issue = CustomerIssue(
            order_number="  abc123  ",
            category=ProblemCategory.OTHER,
            description="Some long description here.",
            urgency=UrgencyLevel.LOW,
        )
        assert issue.order_number == "ABC123"

    def test_invalid_order_number(self):
        with pytest.raises(ValidationError):
            CustomerIssue(
                order_number="ab",
                category=ProblemCategory.OTHER,
                description="Some long description here.",
                urgency=UrgencyLevel.LOW,
            )

    def test_short_description(self):
        with pytest.raises(ValidationError):
            CustomerIssue(
                order_number="ABC12345",
                category=ProblemCategory.OTHER,
                description="Too short",
                urgency=UrgencyLevel.LOW,
            )


class TestPartialCustomerIssue:
    def test_empty_issue_is_not_complete(self):
        issue = PartialCustomerIssue()
        assert not issue.is_complete()
        assert issue.missing_fields() == [
            "order_number",
            "category",
            "description",
            "urgency",
        ]

    def test_partial_issue(self):
        issue = PartialCustomerIssue(order_number="ORD12345")
        assert issue.order_number == "ORD12345"
        assert issue.missing_fields() == ["category", "description", "urgency"]

    def test_invalid_partial_order_number(self):
        with pytest.raises(ValidationError):
            PartialCustomerIssue(order_number="ab")

    def test_to_complete_issue(self):
        issue = PartialCustomerIssue(
            order_number="ORD12345",
            category=ProblemCategory.DELIVERY,
            description="Package arrived late.",
            urgency=UrgencyLevel.MEDIUM,
        )
        complete = issue.to_complete_issue()
        assert isinstance(complete, CustomerIssue)


class TestConversation:
    def test_create_conversation(self):
        conv = Conversation()
        assert conv.id is not None
        assert conv.messages == []
        assert conv.extracted_issue is None
        assert not conv.is_complete

    def test_add_message(self):
        conv = Conversation()
        conv.add_message("user", "I need help")
        assert len(conv.messages) == 1
        assert conv.messages[0].role == "user"

    def test_complete_requires_issue_and_summary(self):
        conv = Conversation()
        with pytest.raises(ValidationError):
            conv.complete()

        issue = CustomerIssue(
            order_number="ORD12345",
            category=ProblemCategory.DELIVERY,
            description="The order arrived three days late.",
            urgency=UrgencyLevel.MEDIUM,
        )
        conv.update_issue(issue)
        with pytest.raises(ValidationError):
            conv.complete()

        conv.update_summary(IssueSummary(key_points=["Late delivery"], sentiment="negative"))
        conv.complete()
        assert conv.is_complete

    def test_serialization_roundtrip(self):
        conv = Conversation()
        conv.add_message("user", "My order is late")
        issue = CustomerIssue(
            order_number="ORD12345",
            category=ProblemCategory.DELIVERY,
            description="The order arrived three days late.",
            urgency=UrgencyLevel.MEDIUM,
        )
        conv.update_issue(issue)
        conv.update_summary(IssueSummary(key_points=["Late delivery"], sentiment="negative"))
        conv.complete()

        data = conv.to_dict()
        restored = Conversation.from_dict(data)

        assert restored.id == conv.id
        assert len(restored.messages) == 1
        assert restored.extracted_issue.order_number == "ORD12345"
        assert restored.is_complete
        assert restored.version == conv.version

    def test_set_language(self):
        conv = Conversation()
        conv.set_language("ES")
        assert conv.language == "es"

    def test_set_language_rejects_empty(self):
        conv = Conversation()
        with pytest.raises(ValidationError):
            conv.set_language("   ")

    def test_mark_incomplete(self):
        conv = Conversation()
        issue = CustomerIssue(
            order_number="ORD12345",
            category=ProblemCategory.DELIVERY,
            description="The order arrived three days late.",
            urgency=UrgencyLevel.MEDIUM,
        )
        conv.update_issue(issue)
        conv.update_summary(IssueSummary(key_points=["Late"], sentiment="negative"))
        conv.complete()
        assert conv.is_complete

        conv.mark_incomplete()
        assert not conv.is_complete

    def test_update_flags(self):
        conv = Conversation()
        conv.update_flags(requires_escalation=True)
        assert conv.flags.requires_escalation is True
        assert conv.flags.empathy_injected is False


class TestIssueSummary:
    def test_valid_summary(self):
        summary = IssueSummary(key_points=["Late delivery"], sentiment="negative")
        assert summary.sentiment == Sentiment.NEGATIVE.value

    def test_invalid_sentiment(self):
        with pytest.raises(ValidationError):
            IssueSummary(key_points=["Late delivery"], sentiment="confused")


class TestExtractedData:
    def test_valid_data(self):
        conversation_id = uuid4()
        issue = CustomerIssue(
            order_number="ord12345",
            category=ProblemCategory.DELIVERY,
            description="Package arrived late and damaged.",
            urgency=UrgencyLevel.HIGH,
        )
        data = ExtractedData(
            conversation_id=conversation_id,
            issue=issue,
            summary_key_points=["Late delivery", "Damaged package"],
            sentiment="negative",
        )
        assert data.conversation_id == conversation_id
        assert data.order_number == "ORD12345"
        assert data.category == ProblemCategory.DELIVERY
        assert data.urgency == UrgencyLevel.HIGH
        assert data.sentiment == Sentiment.NEGATIVE.value

    def test_normalization(self):
        issue = CustomerIssue(
            order_number="  abc987  ",
            category=ProblemCategory.REFUND,
            description="  I want a refund.  ",
            urgency=UrgencyLevel.LOW,
        )
        data = ExtractedData(
            conversation_id=uuid4(),
            issue=issue,
            summary_key_points=["  Refund  ", "", "  Money back  "],
            sentiment="  FRUSTRATED  ",
        )
        assert data.order_number == "ABC987"
        assert data.description == "I want a refund."
        assert data.summary_key_points == ["Refund", "Money back"]
        assert data.sentiment == Sentiment.FRUSTRATED.value

    def test_serialization_roundtrip(self):
        conversation_id = uuid4()
        issue = CustomerIssue(
            order_number="ORD99999",
            category=ProblemCategory.PRODUCT_DEFECT,
            description="The screen is cracked.",
            urgency=UrgencyLevel.MEDIUM,
        )
        data = ExtractedData(
            conversation_id=conversation_id,
            issue=issue,
            summary_key_points=["Defective screen"],
            sentiment="negative",
        )
        restored = ExtractedData.from_dict(data.to_dict())
        assert restored.conversation_id == conversation_id
        assert restored.order_number == "ORD99999"
        assert restored.category == ProblemCategory.PRODUCT_DEFECT
        assert restored.urgency == UrgencyLevel.MEDIUM
