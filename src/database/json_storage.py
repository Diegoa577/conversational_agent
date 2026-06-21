import json
import logging
import re
import shutil
import time
from pathlib import Path
from typing import Any

from filelock import FileLock

from src.domain.exceptions import ConflictError, ValidationError

logger = logging.getLogger(__name__)


class JsonStorage:
    """Low-level JSON file storage with file-based locking for concurrency safety."""

    _VALID_KEY_PATTERN = re.compile(r"^[A-Za-z0-9_-]+$")

    def __init__(self, storage_dir: Path) -> None:
        self.storage_dir = storage_dir
        self.storage_dir.mkdir(parents=True, exist_ok=True)
        self._quarantine_dir = self.storage_dir / ".quarantine"
        self._quarantine_dir.mkdir(parents=True, exist_ok=True)

    def _sanitize_key(self, key: str) -> str:
        if not isinstance(key, str) or not key:
            raise ValueError("Storage key must be a non-empty string")
        if not self._VALID_KEY_PATTERN.match(key):
            raise ValueError(
                f"Invalid storage key '{key}': only alphanumeric, '-' and '_' are allowed"
            )
        return key

    def _file_path(self, key: str) -> Path:
        safe_key = self._sanitize_key(key)
        return self.storage_dir / f"{safe_key}.json"

    def _lock_path(self, key: str) -> Path:
        safe_key = self._sanitize_key(key)
        return self.storage_dir / f"{safe_key}.lock"

    def save(
        self,
        key: str,
        data: dict[str, Any],
        expected_version: int | None = None,
    ) -> None:
        file_path = self._file_path(key)
        lock_path = self._lock_path(key)
        temp_path = file_path.with_suffix(".tmp")
        with FileLock(lock_path):
            if expected_version is not None and file_path.exists():
                current = self._load_unsafe(file_path)
                current_version = current.get("version", 0)
                if current_version != expected_version:
                    raise ConflictError(
                        f"Version conflict for key '{key}': "
                        f"expected {expected_version}, found {current_version}"
                    )
            with temp_path.open("w", encoding="utf-8") as f:
                json.dump(data, f, indent=2, ensure_ascii=False)
            _replace_with_retry(temp_path, file_path)

    def load(self, key: str) -> dict[str, Any] | None:
        file_path = self._file_path(key)
        if not file_path.exists():
            return None
        lock_path = self._lock_path(key)
        with FileLock(lock_path):
            return self._load_unsafe(file_path)

    def _quarantine(self, file_path: Path) -> Path:
        """Move a corrupt file out of the main storage directory for inspection."""
        destination = self._quarantine_dir / f"{file_path.stem}_{_timestamp()}.json"
        shutil.move(str(file_path), str(destination))
        return destination

    def _load_unsafe(self, file_path: Path) -> dict[str, Any]:
        try:
            with file_path.open("r", encoding="utf-8") as f:
                return json.load(f)  # type: ignore[no-any-return]
        except json.JSONDecodeError as exc:
            logger.error("Corrupted JSON file %s: %s", file_path, exc)
            quarantine_path = self._quarantine(file_path)
            logger.warning("Moved corrupt file to quarantine: %s", quarantine_path)
            raise ValidationError(
                f"Corrupted JSON file {file_path}: {exc}"
            ) from exc

    def list_keys(self) -> list[str]:
        """Return all stored keys, derived from JSON files in the storage directory."""
        return sorted(path.stem for path in self.storage_dir.glob("*.json"))

    def delete(self, key: str) -> bool:
        """Remove the stored file for ``key`` if it exists.

        Returns ``True`` if a file was deleted, ``False`` otherwise.
        """
        file_path = self._file_path(key)
        lock_path = self._lock_path(key)
        with FileLock(lock_path):
            if not file_path.exists():
                return False
            file_path.unlink(missing_ok=True)
        return True


def _timestamp() -> int:
    """Return the current time as an integer timestamp for quarantine suffixes."""
    from datetime import datetime, timezone

    return int(datetime.now(timezone.utc).timestamp())


def _replace_with_retry(src: Path, dst: Path, max_attempts: int = 10) -> None:
    """Atomically replace ``dst`` with ``src``.

    Windows can briefly deny access to a file while anti-virus scanners or
    other processes release their handles. Retry a few times before giving up.
    """
    for attempt in range(max_attempts):
        try:
            src.replace(dst)
            return
        except PermissionError as exc:
            if attempt == max_attempts - 1:
                raise
            logger.debug(
                "Retrying atomic replace for %s -> %s after error: %s",
                src,
                dst,
                exc,
            )
            time.sleep(0.05)
