"""Swappable embedding interface and local BGE implementation."""

from typing import Protocol


class Embedder(Protocol):
    model_name: str
    dimensions: int

    def embed(self, texts: list[str]) -> list[list[float]]: ...


class SentenceTransformerEmbedder:
    def __init__(self, model_name: str, dimensions: int = 384) -> None:
        from sentence_transformers import SentenceTransformer

        self.model_name = model_name
        self.dimensions = dimensions
        self._model = SentenceTransformer(model_name)
        actual = self._model.get_sentence_embedding_dimension()
        if actual != dimensions:
            raise ValueError(f"{model_name} has {actual} dimensions, expected {dimensions}")

    def embed(self, texts: list[str]) -> list[list[float]]:
        if not texts:
            return []
        vectors = self._model.encode(texts, normalize_embeddings=True,
                                     convert_to_numpy=True, batch_size=32)
        return vectors.tolist()


def load_tokenizer(model_name: str):
    from transformers import AutoTokenizer

    return AutoTokenizer.from_pretrained(model_name)
