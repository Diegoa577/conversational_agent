import json
from pathlib import Path
from uuid import uuid4

import pytest

from src.database.json_storage import JsonStorage
from src.domain.entities import Conversation, CustomerIssue
from src.domain.extracted_data import ExtractedData
from src.domain.value_objects import ProblemCategory, UrgencyLevel
from src.repositories.conversation_repository import JsonConversationRepository
from src.repositories.extracted_data_repository import JsonExtractedDataRepository


@pytest.fixture
def conversation_repo(tmp_path: Path):
    storage = JsonStorage(storage_dir=tmp_path / "conversations")
    return JsonConversationRepository(storage=storage)


@pytest.fixture
def extracted_data_repo(tmp_path: Path):
    storage = JsonStorage(storage_dir=tmp_path / "extracted")
    return JsonExtractedDataRepository(storage=storage)


class TestJsonConversationRepository:
    def test_save_and_get(self, conversation_repo):
        conv = Conversation()
        conv.add_message("user", "Hello")
        conversation_repo.save(conv)

        loaded = conversation_repo.get_by_id(conv.id)
        assert loaded is not None
        assert loaded.id == conv.id
        assert len(loaded.messages) == 1

    def test_get_not_found(self, conversation_repo):
        result = conversation_repo.get_by_id(uuid4())
        assert result is None

    def test_persisted_issue(self, conversation_repo):
        conv = Conversation()
        conv.add_message("user", "Problem")
        conv.update_issue(
            CustomerIssue(
                order_number="ABC12345",
                category=ProblemCategory.PRODUCT_DEFECT,
                description="The product arrived broken and unusable.",
                urgency=UrgencyLevel.HIGH,
            )
        )
        conversation_repo.save(conv)

        loaded = conversation_repo.get_by_id(conv.id)
        assert loaded.extracted_issue.category == ProblemCategory.PRODUCT_DEFECT

    def test_files_created(self, conversation_repo):
        conv = Conversation()
        conversation_repo.save(conv)
        expected_file = conversation_repo.storage._file_path(str(conv.id))
        assert expected_file.exists()

    def test_list_all(self, conversation_repo):
        conv1 = Conversation()
        conv2 = Conversation()
        conversation_repo.save(conv1)
        conversation_repo.save(conv2)

        conversations = conversation_repo.list_all()
        assert len(conversations) == 2
        assert {conv.id for conv in conversations} == {conv1.id, conv2.id}

    def test_delete(self, conversation_repo):
        conv = Conversation()
        conversation_repo.save(conv)

        assert conversation_repo.delete(conv.id) is True
        assert conversation_repo.get_by_id(conv.id) is None

    def test_delete_not_found(self, conversation_repo):
        assert conversation_repo.delete(uuid4()) is False

    def test_list_all_ignores_non_uuid_files(self, conversation_repo):
        conv = Conversation()
        conversation_repo.save(conv)

        # A stray non-UUID JSON file must not be returned as a conversation.
        stray_path = conversation_repo.storage._file_path("stray-backup")
        stray_path.parent.mkdir(parents=True, exist_ok=True)
        stray_path.write_text(json.dumps({"not": "a conversation"}), encoding="utf-8")

        conversations = conversation_repo.list_all()
        assert len(conversations) == 1
        assert conversations[0].id == conv.id

    def test_list_all_with_limit(self, conversation_repo):
        conv1 = Conversation()
        conv2 = Conversation()
        conv3 = Conversation()
        conversation_repo.save(conv1)
        conversation_repo.save(conv2)
        conversation_repo.save(conv3)

        conversations = conversation_repo.list_all(limit=2)
        assert len(conversations) == 2

    def test_list_all_with_offset(self, conversation_repo):
        conv1 = Conversation()
        conv2 = Conversation()
        conv3 = Conversation()
        conversation_repo.save(conv1)
        conversation_repo.save(conv2)
        conversation_repo.save(conv3)

        all_conversations = conversation_repo.list_all()
        all_ids = {conv.id for conv in all_conversations}

        first_page = conversation_repo.list_all(limit=2, offset=0)
        second_page = conversation_repo.list_all(limit=2, offset=2)

        assert len(first_page) == 2
        assert len(second_page) == 1
        assert {conv.id for conv in first_page + second_page} == all_ids

    def test_list_all_with_offset_beyond_total(self, conversation_repo):
        conv = Conversation()
        conversation_repo.save(conv)

        conversations = conversation_repo.list_all(offset=10)
        assert conversations == []


class TestJsonExtractedDataRepository:
    def test_save_and_get(self, extracted_data_repo):
        conversation_id = uuid4()
        issue = CustomerIssue(
            order_number="ORD12345",
            category=ProblemCategory.REFUND,
            description="I want a refund for the defective item.",
            urgency=UrgencyLevel.HIGH,
        )
        data = ExtractedData(
            conversation_id=conversation_id,
            issue=issue,
            summary_key_points=["Refund request", "Defective item"],
            sentiment="negative",
        )
        extracted_data_repo.save(data)

        loaded = extracted_data_repo.get_by_conversation_id(conversation_id)
        assert loaded is not None
        assert loaded.conversation_id == conversation_id
        assert loaded.order_number == "ORD12345"
        assert loaded.category == ProblemCategory.REFUND

    def test_get_not_found(self, extracted_data_repo):
        result = extracted_data_repo.get_by_conversation_id(uuid4())
        assert result is None

    def test_files_created(self, extracted_data_repo):
        conversation_id = uuid4()
        issue = CustomerIssue(
            order_number="ORD12345",
            category=ProblemCategory.OTHER,
            description="Some problem description here.",
            urgency=UrgencyLevel.LOW,
        )
        data = ExtractedData(
            conversation_id=conversation_id,
            issue=issue,
            summary_key_points=["Some point"],
            sentiment="neutral",
        )
        extracted_data_repo.save(data)
        expected_file = extracted_data_repo.storage._file_path(str(conversation_id))
        assert expected_file.exists()

    def test_delete_by_conversation_id(self, extracted_data_repo):
        conversation_id = uuid4()
        issue = CustomerIssue(
            order_number="ORD12345",
            category=ProblemCategory.OTHER,
            description="Some problem description here.",
            urgency=UrgencyLevel.LOW,
        )
        data = ExtractedData(
            conversation_id=conversation_id,
            issue=issue,
            summary_key_points=["Some point"],
            sentiment="neutral",
        )
        extracted_data_repo.save(data)

        assert extracted_data_repo.delete_by_conversation_id(conversation_id) is True
        assert extracted_data_repo.get_by_conversation_id(conversation_id) is None

    def test_delete_by_conversation_id_not_found(self, extracted_data_repo):
        assert extracted_data_repo.delete_by_conversation_id(uuid4()) is False
