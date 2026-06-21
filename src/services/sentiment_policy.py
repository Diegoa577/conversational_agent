from dataclasses import dataclass

from src.domain.entities import Conversation
from src.domain.value_objects import Sentiment
from src.utils.i18n import translate_empathy_message


@dataclass
class SentimentAction:
    """Result of applying the sentiment policy to a single assistant turn."""

    reply: str
    empathy_message: str | None = None
    auto_raise_urgency: bool = False
    requires_escalation: bool = False

    @property
    def final_reply(self) -> str:
        """Combine the original reply with an empathy prefix when applicable."""
        if self.empathy_message:
            return f"{self.empathy_message} {self.reply}"
        return self.reply


class SentimentPolicy:
    """
    Deterministic rules that translate detected customer sentiment into
    concrete conversation behaviour.
    """

    FRUSTRATED_SENTIMENTS = {Sentiment.FRUSTRATED.value, Sentiment.ANGRY.value}

    def apply(
        self,
        conversation: Conversation,
        sentiment: str | Sentiment,
        reply: str,
        language: str | None = None,
    ) -> SentimentAction:
        normalized = (
            str(sentiment).strip().lower() if sentiment else Sentiment.NEUTRAL.value
        )
        action = SentimentAction(reply=reply)

        if normalized in self.FRUSTRATED_SENTIMENTS:
            action.empathy_message = translate_empathy_message(language or conversation.language)
            action.requires_escalation = True
            action.auto_raise_urgency = True
            conversation.flags.requires_escalation = True
            conversation.flags.empathy_injected = True

        return action
