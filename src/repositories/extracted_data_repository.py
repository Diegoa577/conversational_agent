from abc import ABC, abstractmethod
from uuid import UUID

from src.database.json_storage import JsonStorage
from src.domain.extracted_data import ExtractedData


class ExtractedDataRepository(ABC):
    """Abstract port for extracted data persistence."""

    @abstractmethod
    def save(self, extracted_data: ExtractedData) -> None:
        """Persist extracted data."""

    @abstractmethod
    def get_by_conversation_id(self, conversation_id: UUID) -> ExtractedData | None:
        """Retrieve extracted data by conversation ID."""

    @abstractmethod
    def delete_by_conversation_id(self, conversation_id: UUID) -> bool:
        """Delete extracted data by conversation ID.

        Returns ``True`` if data existed and was deleted, ``False`` otherwise.
        """


class JsonExtractedDataRepository(ExtractedDataRepository):
    def __init__(self, storage: JsonStorage) -> None:
        self.storage = storage

    def save(self, extracted_data: ExtractedData) -> None:
        self.storage.save(str(extracted_data.conversation_id), extracted_data.to_dict())

    def get_by_conversation_id(self, conversation_id: UUID) -> ExtractedData | None:
        data = self.storage.load(str(conversation_id))
        if data is None:
            return None
        return ExtractedData.from_dict(data)

    def delete_by_conversation_id(self, conversation_id: UUID) -> bool:
        return self.storage.delete(str(conversation_id))
