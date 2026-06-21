import pytest

from src.utils.chunking import TextChunker


class TestTextChunker:
    def test_empty_text(self):
        chunker = TextChunker(chunk_size=100, chunk_overlap=10)
        assert chunker.split("") == []

    def test_short_text_single_chunk(self):
        chunker = TextChunker(chunk_size=100, chunk_overlap=10)
        text = "Short text."
        assert chunker.split(text) == [text]

    def test_long_text_splits_into_multiple_chunks(self):
        chunker = TextChunker(chunk_size=50, chunk_overlap=10)
        text = "First sentence here. Second sentence is longer than the first. Third sentence adds more content to test."
        chunks = chunker.split(text)
        assert len(chunks) > 1
        assert all(
            len(chunk) <= 80 for chunk in chunks
        )  # Allow overshoot due to overlap

    def test_overlap_is_applied(self):
        chunker = TextChunker(chunk_size=40, chunk_overlap=10)
        text = (
            "This is the first sentence of the document. "
            "Here comes the second sentence with extra words. "
            "Finally we have a third sentence to finish."
        )
        chunks = chunker.split(text)
        for i in range(1, len(chunks)):
            prev = chunks[i - 1]
            current = chunks[i]
            # Current chunk should share at least a few trailing characters from the
            # previous chunk (the configured overlap), unless it already starts with them.
            overlap = prev.strip()[-chunker.chunk_overlap:].strip()
            assert current.startswith(overlap) or overlap in current

    def test_invalid_chunk_size(self):
        with pytest.raises(ValueError):
            TextChunker(chunk_size=0, chunk_overlap=0)

    def test_invalid_overlap(self):
        with pytest.raises(ValueError):
            TextChunker(chunk_size=100, chunk_overlap=100)

    def test_long_sentence_character_split(self):
        chunker = TextChunker(chunk_size=20, chunk_overlap=5)
        text = "A" * 100
        chunks = chunker.split(text)
        assert len(chunks) > 1
        assert chunks[0] == "A" * 20
        assert all(len(chunk) <= 20 for chunk in chunks)
        # With overlap, joined chunks reconstruct the start of the text.
        assert chunks[0][:20] == text[:20]
