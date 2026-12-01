import math

import pytest

from docmind.db import vector_literal
from docmind.llm import summarize_document


class RecordingProvider:
    provider_name = "test"
    model_name = "test-summary"

    def __init__(self):
        self.inputs = []

    def summarize(self, filename, text):
        self.inputs.append(text)
        return "First supported point. Second supported point. Third supported point."


def test_long_document_summary_reads_the_end():
    provider = RecordingProvider()
    summary = summarize_document(provider, "synthetic.txt", "word " * 7000 + "FINAL_SECTION")
    assert len(provider.inputs) > 1
    assert any("FINAL_SECTION" in text for text in provider.inputs)
    assert summary.count("point") == 3


def test_vector_rejects_wrong_dimensions_and_nonfinite_values():
    with pytest.raises(ValueError):
        vector_literal([1.0], 2)
    with pytest.raises(ValueError):
        vector_literal([math.nan, 1.0], 2)
    assert vector_literal([1.0, 0.0], 2) == "[1,0]"
