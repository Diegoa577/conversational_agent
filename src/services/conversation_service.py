import asyncio
import logging
from typing import Any
from uuid import UUID

from src.config.settings import Settings
from src.domain.entities import (
    Conversation,
    CustomerIssue,
    IssueSummary,
    PartialCustomerIssue,
)
from src.domain.exceptions import (
    ConflictError,
    ConversationNotFoundError,
    ValidationError,
)
from src.domain.extracted_data import ExtractedData
from src.domain.value_objects import ProblemCategory, Sentiment, UrgencyLevel
from src.models.schemas import (
    ConversationSchema,
    ConversationUpdateRequest,
    IssueSummarySchema,
    SendMessageRequest,
    SendMessageResponse,
    issue_schema_for,
    map_conversation_to_schema,
)
from src.repositories.conversation_repository import ConversationRepository
from src.repositories.extracted_data_repository import ExtractedDataRepository
from src.services.llm_service import LLMService
from src.services.rag_service import RagService
from src.services.sentiment_policy import SentimentPolicy
from src.utils.i18n import (
    detect_language,
    translate_category,
    translate_fallback_reply,
    translate_summary_default,
    translate_summary_key_point,
    translate_summary_label_category,
    translate_summary_label_issue,
)

logger = logging.getLogger(__name__)


class ConversationService:
    MAX_SEND_ATTEMPTS = 3

    def __init__(
        self,
        conversation_repository: ConversationRepository,
        extracted_data_repository: ExtractedDataRepository,
        llm_service: LLMService | None = None,
        rag_service: RagService | None = None,
        sentiment_policy: SentimentPolicy | None = None,
        settings: Settings | None = None,
    ) -> None:
        self.conversation_repository = conversation_repository
        self.extracted_data_repository = extracted_data_repository
        self.llm_service = llm_service
        self.rag_service = rag_service
        self.sentiment_policy = sentiment_policy or SentimentPolicy()
        self.settings = settings or Settings()

    def create_conversation(self) -> ConversationSchema:
        conversation = Conversation()
        self.conversation_repository.save(conversation)
        return map_conversation_to_schema(conversation)

    async def send_message(
        self,
        conversation_id: UUID,
        request: SendMessageRequest,
        llm_service: LLMService | None = None,
    ) -> SendMessageResponse:
        llm_service = llm_service or self.llm_service
        if llm_service is None:
            raise ValueError("An LLM service must be provided to send a message.")

        last_conflict: ConflictError | None = None
        for attempt in range(self.MAX_SEND_ATTEMPTS):
            try:
                return await self._send_message_once(
                    conversation_id, request, llm_service
                )
            except ConflictError as exc:
                last_conflict = exc
                if attempt == self.MAX_SEND_ATTEMPTS - 1:
                    raise ConflictError(
                        f"Could not send message after {self.MAX_SEND_ATTEMPTS} "
                        f"attempts: {exc}"
                    ) from exc
        # Unreachable, but keeps type checkers happy.
        raise last_conflict or ConflictError("Unexpected conflict")

    async def _send_message_once(
        self,
        conversation_id: UUID,
        request: SendMessageRequest,
        llm_service: LLMService,
    ) -> SendMessageResponse:
        conversation = self.conversation_repository.get_by_id(conversation_id)
        if not conversation:
            raise ConversationNotFoundError(
                f"Conversation {conversation_id} not found"
            )

        if conversation.is_complete:
            raise ValidationError(
                f"Conversation {conversation_id} is already complete; no more messages can be sent.",
                code="conversation_already_complete",
                params={"conversation_id": str(conversation_id)},
            )

        # Capture version before mutating; used for optimistic locking.
        base_version = conversation.version

        conversation.add_message("user", request.content)
        # Persist the user message immediately so it survives any LLM failure.
        self.conversation_repository.save(
            conversation, expected_version=base_version
        )
        # Version on disk after the user message was saved. The final save
        # must use this as its expected version because subsequent in-memory
        # mutations will bump conversation.version further.
        post_user_version = conversation.version

        # Preserve the conversation language once it has been set, unless the
        # client explicitly requests a change. Detect on the very first turn.
        if request.language is not None:
            language = request.language
        elif len(conversation.messages) == 1:
            language = detect_language(request.content)
        else:
            language = conversation.language
        conversation.language = language

        # Wrap user content in delimiters to reduce prompt-injection risk.
        history = [
            {
                "role": msg.role,
                "content": (
                    f"<user_input>\n{msg.content}\n</user_input>"
                    if msg.role == "user"
                    else msg.content
                ),
            }
            for msg in conversation.messages
            if msg.role in {"user", "assistant"}
        ]

        knowledge_context = None
        if self.rag_service:
            try:
                timeout = self.settings.rag_timeout_seconds
                knowledge_context = await asyncio.wait_for(
                    asyncio.to_thread(
                        self.rag_service.search,
                        request.content,
                        top_k=2,
                        language=language,
                    ),
                    timeout=timeout,
                )
            except asyncio.TimeoutError:
                logger.warning("RAG search timed out; continuing without context.")
                knowledge_context = ""

        llm_response = await llm_service.generate_response(
            history,
            knowledge_context,
            language=language,
        )

        extracted_issue = self._parse_extracted_issue(
            llm_response.get("extracted_issue")
        )
        if extracted_issue:
            conversation.update_issue(
                self._merge_issue(conversation.extracted_issue, extracted_issue)
            )

        sentiment = str(llm_response.get("sentiment", Sentiment.NEUTRAL.value)).lower()
        if sentiment not in {s.value for s in Sentiment}:
            sentiment = Sentiment.NEUTRAL.value

        summary = self._parse_summary(llm_response.get("summary"))
        if summary:
            conversation.update_summary(summary)
        else:
            # Persist the latest sentiment even while the conversation is ongoing,
            # so the UI shows the correct sentiment after reloading the conversation.
            conversation.update_summary(
                self._build_auto_summary(conversation, sentiment)
            )

        reply = llm_response.get("reply", "")
        sentiment_action = self.sentiment_policy.apply(conversation, sentiment, reply)

        # Ensure we never persist an empty assistant reply.
        final_reply = sentiment_action.final_reply or translate_fallback_reply(language)

        if sentiment_action.auto_raise_urgency:
            self._apply_urgency_override(conversation)

        if sentiment_action.requires_escalation:
            conversation.update_flags(requires_escalation=True)
        if sentiment_action.empathy_message:
            conversation.update_flags(empathy_injected=True)

        if llm_response.get("is_complete") and conversation.extracted_issue:
            if not conversation.summary:
                conversation.update_summary(
                    self._build_auto_summary(
                        conversation,
                        sentiment,
                    )
                )
            try:
                conversation.complete()
                self._save_extracted_data(conversation)
            except ValidationError:
                # LLM thought it was complete but domain invariants disagree.
                pass

        conversation.add_message(
            "assistant", final_reply, empathy_message=sentiment_action.empathy_message
        )
        # The final save must match the version that was persisted after the
        # user message, because all intermediate mutations happened in memory.
        self.conversation_repository.save(
            conversation, expected_version=post_user_version
        )

        missing_fields = self._compute_missing_fields(conversation)

        return SendMessageResponse(
            conversation_id=conversation.id,
            reply=final_reply,
            extracted_issue=issue_schema_for(
                conversation.extracted_issue, conversation.language
            ),
            missing_fields=missing_fields,
            summary=IssueSummarySchema(**conversation.summary.to_dict())
            if conversation.summary
            else None,
            is_complete=conversation.is_complete,
            sentiment=Sentiment(sentiment),
            language=conversation.language,
            requires_escalation=conversation.flags.requires_escalation,
            empathy_message=sentiment_action.empathy_message,
            provider=request.provider,
            model=request.model,
        )

    def get_conversation(self, conversation_id: UUID) -> ConversationSchema:
        conversation = self.conversation_repository.get_by_id(conversation_id)
        if not conversation:
            raise ConversationNotFoundError(f"Conversation {conversation_id} not found")
        return map_conversation_to_schema(conversation)

    def list_conversations(
        self,
        limit: int | None = None,
        offset: int = 0,
    ) -> list[ConversationSchema]:
        conversations = self.conversation_repository.list_all(
            limit=limit, offset=offset
        )
        conversations = sorted(
            conversations, key=lambda conv: conv.updated_at, reverse=True
        )
        return [map_conversation_to_schema(conv) for conv in conversations]

    def update_conversation(
        self,
        conversation_id: UUID,
        request: ConversationUpdateRequest,
    ) -> ConversationSchema:
        conversation = self.conversation_repository.get_by_id(conversation_id)
        if not conversation:
            raise ConversationNotFoundError(f"Conversation {conversation_id} not found")

        if request.language is not None:
            conversation.set_language(request.language)

        if request.is_complete is not None:
            if request.is_complete:
                conversation.complete()
            else:
                conversation.mark_incomplete()

        if request.flags is not None:
            conversation.update_flags(
                requires_escalation=request.flags.requires_escalation,
                empathy_injected=request.flags.empathy_injected,
            )

        self.conversation_repository.save(conversation)
        return map_conversation_to_schema(conversation)

    def delete_conversation(self, conversation_id: UUID) -> None:
        # Delete extracted data first to avoid orphaned records.
        self.extracted_data_repository.delete_by_conversation_id(conversation_id)
        deleted = self.conversation_repository.delete(conversation_id)
        if not deleted:
            raise ConversationNotFoundError(f"Conversation {conversation_id} not found")

    def _apply_urgency_override(self, conversation: Conversation) -> None:
        """Raise urgency to high for frustrated customers when not already set."""
        issue = conversation.extracted_issue
        if issue is None:
            return
        if issue.urgency == UrgencyLevel.HIGH:
            return
        if isinstance(issue, PartialCustomerIssue):
            conversation.update_issue(
                PartialCustomerIssue(
                    order_number=issue.order_number,
                    category=issue.category,
                    description=issue.description,
                    urgency=UrgencyLevel.HIGH,
                )
            )
        else:
            conversation.update_issue(issue.with_urgency(UrgencyLevel.HIGH))

    def _save_extracted_data(self, conversation: Conversation) -> None:
        issue = conversation.extracted_issue
        if issue is None or not issue.is_complete() or not conversation.summary:
            return

        complete_issue = (
            issue.to_complete_issue()
            if isinstance(issue, PartialCustomerIssue)
            else issue
        )
        extracted_data = ExtractedData(
            conversation_id=conversation.id,
            issue=complete_issue,
            summary_key_points=conversation.summary.key_points,
            sentiment=conversation.summary.sentiment,
        )
        self.extracted_data_repository.save(extracted_data)

    @staticmethod
    def _build_auto_summary(
        conversation: Conversation,
        sentiment: str,
    ) -> IssueSummary:
        issue = conversation.extracted_issue
        key_points: list[str] = []
        if issue is not None:
            if issue.order_number:
                key_points.append(
                    translate_summary_key_point(
                        conversation.language,
                        issue.order_number,
                    )
                )
            if issue.category:
                key_points.append(
                    f"{translate_summary_label_category(conversation.language)}: "
                    f"{translate_category(issue.category, conversation.language)}"
                )
            if issue.description:
                key_points.append(
                    f"{translate_summary_label_issue(conversation.language)}: {issue.description}"
                )
        if not key_points:
            key_points.append(translate_summary_default(conversation.language))
        return IssueSummary(key_points=key_points, sentiment=sentiment)

    @staticmethod
    def _compute_missing_fields(conversation: Conversation) -> list[str]:
        """Return the list of required fields still missing from the issue."""
        issue = conversation.extracted_issue
        if issue is None:
            return ["order_number", "category", "description", "urgency"]
        return issue.missing_fields()

    @staticmethod
    def _parse_extracted_issue(
        data: dict[str, Any] | None,
    ) -> PartialCustomerIssue | None:
        if not data:
            return None

        # If every field is null, there is nothing to merge yet.
        if all(
            data.get(field) is None
            for field in ("order_number", "category", "description", "urgency")
        ):
            return None

        try:
            category = data.get("category")
            urgency = data.get("urgency")
            return PartialCustomerIssue(
                order_number=data.get("order_number"),
                category=ProblemCategory(str(category).lower()) if category else None,
                description=data.get("description"),
                urgency=UrgencyLevel(str(urgency).lower()) if urgency else None,
            )
        except (KeyError, ValueError, ValidationError, AttributeError):
            return None

    @staticmethod
    def _merge_issue(
        existing: CustomerIssue | PartialCustomerIssue | None,
        partial: PartialCustomerIssue,
    ) -> CustomerIssue | PartialCustomerIssue:
        """Merge a newly extracted partial issue onto the existing one."""
        if existing is None:
            return partial
        if isinstance(existing, CustomerIssue):
            # Keep the complete issue; partial updates should not degrade it.
            return existing
        return PartialCustomerIssue(
            order_number=partial.order_number or existing.order_number,
            category=partial.category or existing.category,
            description=partial.description or existing.description,
            urgency=partial.urgency or existing.urgency,
        )

    @staticmethod
    def _parse_summary(data: dict[str, Any] | None) -> IssueSummary | None:
        if not data:
            return None

        sentiment = data.get("sentiment") or Sentiment.NEUTRAL.value
        try:
            return IssueSummary(
                key_points=data.get("key_points", []),
                sentiment=sentiment,
            )
        except (KeyError, ValueError, ValidationError, AttributeError):
            return None


