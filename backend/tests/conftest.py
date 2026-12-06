"""테스트 공통: 임시 데이터 폴더, 가짜 임베딩, 작은 가상 데이터로 한 번 학습한 DB."""

import hashlib
import math

import pytest
from django.core.management import call_command

from rag import store
from rag.embedder import set_embedder


class FakeEmbedder:
    """글자 2-gram 해시 벡터. 글자가 겹칠수록 가깝다 (실제 모델 없이 검색 흐름을 확인)."""
    dim = 256

    def _vec(self, text: str) -> list[float]:
        v = [0.0] * self.dim
        t = text.replace(" ", "")
        for i in range(len(t) - 1):
            v[int(hashlib.md5(t[i:i + 2].encode()).hexdigest(), 16) % self.dim] += 1
        norm = math.sqrt(sum(x * x for x in v)) or 1.0
        return [x / norm for x in v]

    def queries(self, texts):
        return [self._vec(t) for t in texts]

    def passages(self, texts):
        return [self._vec(t) for t in texts]


@pytest.fixture(scope="session")
def django_db_setup(django_db_setup, django_db_blocker, tmp_path_factory):
    """세션에 한 번: 작은 데이터 생성 → 학습 → 색인 (평가는 빠르게 건너뜀)."""
    from django.conf import settings
    settings.CHROMA_DIR = tmp_path_factory.mktemp("chroma")
    settings.MODEL_DIR = tmp_path_factory.mktemp("models")       # 실제 학습 결과를 덮어쓰지 않게
    settings.LLM["api_key"] = ""
    store.reset_client()
    set_embedder(FakeEmbedder())
    with django_db_blocker.unblock():
        call_command("generate_data", ads=500, seed=7)
        call_command("train", seeds=2)
        call_command("index")
    yield
    set_embedder(None)
    store.reset_client()
