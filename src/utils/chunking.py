import re

# Common abbreviations and patterns whose periods should not be treated as
# sentence boundaries. They are replaced by placeholders before splitting and
# restored afterwards.
_ABBREVIATIONS = [
    "dr",
    "mr",
    "mrs",
    "ms",
    "prof",
    "sr",
    "sra",
    "st",
    "etc",
    "eg",
    "ie",
    "vs",
    "vol",
    "vols",
    "inc",
    "ltd",
    "corp",
    "llc",
    "co",
    "us",
    "usa",
    "uk",
    "eu",
    "un",
    "a.m",
    "p.m",
    "e.g",
    "i.e",
    "et al",
]


class TextChunker:
    """
    Splits long documents into overlapping chunks.

    Tries to respect sentence boundaries by splitting on period+space or newlines
    when possible, while protecting common abbreviations, URLs and decimal numbers.
    Falls back to character-level splitting for very long sentences.
    """

    def __init__(self, chunk_size: int = 500, chunk_overlap: int = 50) -> None:
        if chunk_size <= 0:
            raise ValueError("chunk_size must be positive")
        if chunk_overlap < 0 or chunk_overlap >= chunk_size:
            raise ValueError(
                "chunk_overlap must be non-negative and less than chunk_size"
            )
        self.chunk_size = chunk_size
        self.chunk_overlap = chunk_overlap

    def split(self, text: str) -> list[str]:
        text = text.strip()
        if not text:
            return []
        if len(text) <= self.chunk_size:
            return [text]

        protected_text, placeholders = self._protect_boundaries(text)
        sentences = self._split_into_sentences(protected_text)
        chunks: list[str] = []
        current_chunk = ""

        for sentence in sentences:
            sentence = sentence.strip()
            if not sentence:
                continue

            if len(current_chunk) + len(sentence) + 1 <= self.chunk_size:
                current_chunk = f"{current_chunk} {sentence}".strip()
                continue

            if current_chunk:
                chunks.append(current_chunk)

            if len(sentence) <= self.chunk_size:
                current_chunk = sentence
            else:
                sub_chunks = self._split_long_text(sentence)
                chunks.extend(sub_chunks[:-1])
                current_chunk = sub_chunks[-1]

        if current_chunk:
            chunks.append(current_chunk)

        chunks = self._apply_overlap(chunks)
        return [self._restore_boundaries(chunk, placeholders) for chunk in chunks]

    @staticmethod
    def _protect_boundaries(text: str) -> tuple[str, dict[str, str]]:
        """
        Replace abbreviations, URLs and decimals with placeholders so they are
        not split mid-token.
        """
        placeholders: dict[str, str] = {}
        counter = 0

        def _add_placeholder(match: re.Match) -> str:
            nonlocal counter
            key = f"__CHUNKPROTECT_{counter:04d}__"
            placeholders[key] = match.group(0)
            counter += 1
            return key

        # URLs (http/https/ftp) and email-like fragments.
        text = re.sub(
            r"https?://[^\s]+|www\.[^\s]+",
            _add_placeholder,
            text,
        )

        # Decimal numbers (e.g. 3.14, $5.99).
        text = re.sub(
            r"(?:\$|€|£)?\d+\.\d+",
            _add_placeholder,
            text,
        )

        # Abbreviations (case-insensitive, require trailing period).
        pattern = re.compile(
            r"\b(?:" + "|".join(re.escape(a) for a in _ABBREVIATIONS) + r")\.",
            re.IGNORECASE,
        )
        text = pattern.sub(_add_placeholder, text)

        return text, placeholders

    @staticmethod
    def _restore_boundaries(text: str, placeholders: dict[str, str]) -> str:
        for key, original in placeholders.items():
            text = text.replace(key, original)
        return text

    @staticmethod
    def _split_into_sentences(text: str) -> list[str]:
        parts = re.split(r"(?<=[.!?])\s+|\n+", text)
        return [p.strip() for p in parts if p.strip()]

    def _split_long_text(self, text: str) -> list[str]:
        """Split a long string into overlapping character-level chunks."""
        chunks: list[str] = []
        start = 0
        step = self.chunk_size - self.chunk_overlap
        while start < len(text):
            end = min(start + self.chunk_size, len(text))
            chunks.append(text[start:end])
            if end == len(text):
                break
            start += step
        return chunks

    def _apply_overlap(self, chunks: list[str]) -> list[str]:
        if not chunks or self.chunk_overlap == 0:
            return chunks

        overlapped: list[str] = [chunks[0]]
        for i in range(1, len(chunks)):
            prev_chunk = chunks[i - 1]
            current_chunk = chunks[i]
            overlap_text = prev_chunk[-self.chunk_overlap :]
            # Avoid duplicating overlap if current chunk already starts with it.
            if current_chunk.startswith(overlap_text):
                overlapped.append(current_chunk)
            else:
                overlapped.append(f"{overlap_text} {current_chunk}".strip())
        return overlapped
