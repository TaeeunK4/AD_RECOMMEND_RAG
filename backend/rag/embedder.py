"""문장 임베딩 (multilingual-e5, 로컬 CPU).

e5는 입력 앞에 "query: " / "passage: "를 붙여야 성능이 나온다.
모델은 처음 쓸 때 한 번만 불러오고, 테스트에서는 set_embedder로 가짜를 끼운다.
"""

from functools import lru_cache

from django.conf import settings


class E5Embedder:
    def __init__(self, model_name: str):
        from sentence_transformers import SentenceTransformer
        self.model = SentenceTransformer(model_name, device="cpu")

    def _encode(self, texts: list[str]) -> list[list[float]]:
        return self.model.encode(texts, normalize_embeddings=True, batch_size=64).tolist()

    def queries(self, texts: list[str]) -> list[list[float]]:
        return self._encode([f"query: {t}" for t in texts])

    def passages(self, texts: list[str]) -> list[list[float]]:
        return self._encode([f"passage: {t}" for t in texts])


_override = None


def set_embedder(embedder) -> None:
    global _override
    _override = embedder


@lru_cache(maxsize=1)
def _default():
    return E5Embedder(settings.EMBEDDING_MODEL)


def get_embedder():
    return _override or _default()
