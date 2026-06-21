import json
from uuid import uuid4

import pytest

from src.database.json_storage import JsonStorage
from src.domain.exceptions import ValidationError


def _write_json(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data), encoding="utf-8")


class TestJsonStorage:
    def test_save_and_load(self, tmp_path):
        storage = JsonStorage(storage_dir=tmp_path / "store")
        data = {"id": str(uuid4()), "value": 42}
        storage.save("my-key_123", data)

        loaded = storage.load("my-key_123")
        assert loaded == data

    def test_load_missing_key(self, tmp_path):
        storage = JsonStorage(storage_dir=tmp_path / "store")
        assert storage.load("missing") is None

    def test_rejects_path_traversal_key(self, tmp_path):
        storage = JsonStorage(storage_dir=tmp_path / "store")
        with pytest.raises(ValueError, match="Invalid storage key"):
            storage.save("../etc/passwd", {"x": 1})

    def test_rejects_empty_key(self, tmp_path):
        storage = JsonStorage(storage_dir=tmp_path / "store")
        with pytest.raises(ValueError, match="non-empty string"):
            storage.save("", {"x": 1})

    def test_delete_existing_key(self, tmp_path):
        storage = JsonStorage(storage_dir=tmp_path / "store")
        storage.save("to-delete", {"value": 1})

        assert storage.delete("to-delete") is True
        assert storage.load("to-delete") is None

    def test_delete_missing_key(self, tmp_path):
        storage = JsonStorage(storage_dir=tmp_path / "store")
        assert storage.delete("missing") is False

    def test_list_keys_returns_all_json_stems(self, tmp_path):
        storage = JsonStorage(storage_dir=tmp_path / "store")
        valid_uuid = uuid4()
        storage.save(str(valid_uuid), {"value": 1})

        _write_json(storage._file_path("backup"), {"value": 2})
        _write_json(storage._file_path("not-a-uuid"), {"value": 3})

        keys = storage.list_keys()
        assert sorted(keys) == sorted([str(valid_uuid), "backup", "not-a-uuid"])

    def test_load_corrupt_json_raises_and_quarantines(self, tmp_path):
        storage = JsonStorage(storage_dir=tmp_path / "store")
        corrupt_path = storage._file_path("corrupt")
        corrupt_path.parent.mkdir(parents=True, exist_ok=True)
        corrupt_path.write_text("{not valid json", encoding="utf-8")

        with pytest.raises(ValidationError, match="Corrupted JSON"):
            storage.load("corrupt")

        assert not corrupt_path.exists()
        quarantine_files = list(storage._quarantine_dir.glob("corrupt_*.json"))
        assert len(quarantine_files) == 1
