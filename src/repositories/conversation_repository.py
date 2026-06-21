from abc import ABC, abstractmethod
from uuid import UUID, uuid4

from src.database.json_storage import JsonStorage
from src.domain.entities import Conversation
from src.domain.exceptions import ValidationError


def _is_uuid(value: str) -> bool:
    try:
        uuid4() if False else UUID(value)
        return True
    except ValueError:
        return False


class ConversationRepository(ABC):
    """Abstract port for conversation persistence."""

    @abstractmethod
    def save(
        self,
        conversation: Conversation,
        expected_version: int | None = None,
    ) -> None:
        """Persist a conversation aggregate."""

    @abstractmethod
    def get_by_id(self, conversation_id: UUID) -> Conversation | None:
        """Retrieve a conversation by ID, or None if not found."""

    @abstractmethod
    def list_all(
        self,
        limit: int | None = None,
        offset: int = 0,
    ) -> list[Conversation]:
        """Return persisted conversations with optional pagination."""

    @abstractmethod
    def delete(self, conversation_id: UUID) -> bool:
        """Delete a conversation by ID.

        Returns ``True`` if the conversation existed and was deleted,
        ``False`` otherwise.
        """


class JsonConversationRepository(ConversationRepository):
    def __init__(self, storage: JsonStorage) -> None:
        self.storage = storage

    def save(
        self,
        conversation: Conversation,
        expected_version: int | None = None,
    ) -> None:
        self.storage.save(
            str(conversation.id),
            conversation.to_dict(),
            expected_version=expected_version,
        )

    def get_by_id(self, conversation_id: UUID) -> Conversation | None:
        data = self.storage.load(str(conversation_id))
        if data is None:
            return None
        return Conversation.from_dict(data)

    def list_all(
        self,
        limit: int | None = None,
        offset: int = 0,
    ) -> list[Conversation]:
        keys = [key for key in self.storage.list_keys() if _is_uuid(key)]
        paginated = keys[offset:] if limit is None else keys[offset : offset + limit]

        conversations: list[Conversation] = []
        for key in paginated:
            data = self.storage.load(key)
            if data is None:
                continue
            try:
                conversations.append(Conversation.from_dict(data))
            except ValidationError:
                # Skip corrupted conversation files.
                continue
        return conversations

    def delete(self, conversation_id: UUID) -> bool:
        return self.storage.delete(str(conversation_id))
