"""LLM 호출 설정. 실제 네트워크 없이 클라이언트 설정과 빈 응답 처리만 확인한다."""

from types import SimpleNamespace

import pytest
from django.conf import settings

from rag import llm


@pytest.fixture
def fake_key(monkeypatch):
    monkeypatch.setitem(settings.LLM, "api_key", "test-key")
    monkeypatch.setattr(llm, "_client", None)
    yield
    llm._client = None


def test_key_also_sent_as_x_api_key_header(fake_key):
    assert llm._get_client().default_headers["x-api-key"] == "test-key"


def _fake_response(content, finish="stop"):
    choice = SimpleNamespace(message=SimpleNamespace(content=content), finish_reason=finish)
    return SimpleNamespace(choices=[choice])


def test_complete_adds_headroom_and_treats_empty_answer_as_none(fake_key, monkeypatch):
    sent = {}

    def create(**kw):
        sent.update(kw)
        return _fake_response("", finish="length")

    client = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=create)))
    monkeypatch.setattr(llm, "_client", client)
    assert llm.complete("sys", "user", max_tokens=20) is None
    assert sent["max_tokens"] == 20 + llm.REASONING_HEADROOM
    assert "temperature" not in sent                     # 이 모델은 temperature를 받지 않는다


def test_citations_removed_from_answer_but_kept_as_sources():
    from rag.qa import strip_citations
    text, cited = strip_citations("재참여 유형은 차이가 아주 작았어요 [test-rejoin_type]. 그래서 추천에선 안 써요. [scoring]")
    assert text == "재참여 유형은 차이가 아주 작았어요. 그래서 추천에선 안 써요."
    assert cited == {"test-rejoin_type", "scoring"}
