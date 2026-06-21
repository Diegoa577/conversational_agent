from src.domain.entities import Conversation
from src.domain.value_objects import UrgencyLevel
from src.services.sentiment_policy import SentimentAction, SentimentPolicy
from src.utils.i18n import translate_empathy_message


class TestSentimentPolicy:
    def test_neutral_sentiment_does_not_change_reply(self):
        conversation = Conversation()
        policy = SentimentPolicy()

        action = policy.apply(conversation, "neutral", "How can I help?")

        assert action.final_reply == "How can I help?"
        assert action.empathy_message is None
        assert not action.requires_escalation
        assert not conversation.flags.requires_escalation

    def test_negative_sentiment_does_not_escalate(self):
        conversation = Conversation()
        policy = SentimentPolicy()

        action = policy.apply(conversation, "negative", "I'm sorry to hear that.")

        assert action.final_reply == "I'm sorry to hear that."
        assert action.empathy_message is None
        assert not conversation.flags.requires_escalation

    def test_frustrated_sentiment_adds_empathy_and_escalation(self):
        conversation = Conversation()
        policy = SentimentPolicy()

        action = policy.apply(conversation, "frustrated", "Let me look into this.")

        expected_empathy = translate_empathy_message("en")
        assert action.empathy_message == expected_empathy
        assert action.requires_escalation is True
        assert action.final_reply.startswith(expected_empathy)
        assert "Let me look into this." in action.final_reply
        assert conversation.flags.requires_escalation is True
        assert conversation.flags.empathy_injected is True

    def test_frustrated_sentiment_raises_urgency(self):
        conversation = Conversation()
        policy = SentimentPolicy()

        action = policy.apply(
            conversation, "frustrated", "Can you provide more details?"
        )

        assert action.auto_raise_urgency is True

    def test_frustrated_with_existing_urgency_still_raises(self):
        conversation = Conversation()
        issue = type("Issue", (), {"urgency": UrgencyLevel.LOW})()
        conversation.extracted_issue = issue
        policy = SentimentPolicy()

        action = policy.apply(conversation, "frustrated", "We are on it.")

        assert action.auto_raise_urgency is True

    def test_sentiment_action_final_reply_without_empathy(self):
        action = SentimentAction(reply="Thanks.")
        assert action.final_reply == "Thanks."

    def test_sentiment_action_final_reply_with_empathy(self):
        action = SentimentAction(
            reply="We will fix this.",
            empathy_message="I understand this is frustrating.",
        )
        assert (
            action.final_reply == "I understand this is frustrating. We will fix this."
        )
