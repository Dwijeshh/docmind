from docmind.chunking import make_chunks
from docmind.parsing import TextBlock


class WordTokenizer:
    def __init__(self):
        self.words = []

    def encode(self, text, *, add_special_tokens=False):
        start = len(self.words)
        self.words.extend(text.split())
        return list(range(start, len(self.words)))

    def decode(self, tokens, *, skip_special_tokens=True):
        return " ".join(self.words[token] for token in tokens)


def test_chunk_size_overlap_and_metadata():
    tokenizer = WordTokenizer()
    blocks = [TextBlock(" ".join(f"word{i}" for i in range(850)), 2, "Policy", "page 2")]
    chunks = make_chunks(blocks, tokenizer, size=400, overlap=60)
    assert [chunk.token_count for chunk in chunks] == [400, 400, 170]
    assert chunks[0].content.split()[-60:] == chunks[1].content.split()[:60]
    assert all(chunk.page_number == 2 and chunk.section == "Policy" for chunk in chunks)


def test_chunking_never_crosses_page_or_section():
    tokenizer = WordTokenizer()
    blocks = [
        TextBlock("first page text", 1, "Intro", "page 1"),
        TextBlock("second page text", 2, "Intro", "page 2"),
        TextBlock("new section text", 2, "Rules", "page 2"),
    ]
    chunks = make_chunks(blocks, tokenizer)
    assert len(chunks) == 3
    assert [chunk.section for chunk in chunks] == ["Intro", "Intro", "Rules"]
