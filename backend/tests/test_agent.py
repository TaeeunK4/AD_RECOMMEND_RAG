"""자연어 추천. LLM 응답은 가짜로 바꿔 끼운다."""

import json

import pytest

from ads import agent
from rag import llm

pytestmark = pytest.mark.django_db
PARSED = {"name": "블록 퍼즐 신작", "industry": "게임", "shape": "퀴즈형", "os_type": "ANDROID",
          "start_quarter": None, "rejoin_type": None, "start_time": "EVENING", "goal": "cvr", "budget": 3000000}


@pytest.fixture
def fake_llm(monkeypatch):
    replies = {}
    monkeypatch.setattr(llm, "enabled", lambda: True)
    monkeypatch.setattr(llm, "complete", lambda system, user, max_tokens=400: replies.get(system))
    return replies


def test_extract_fills_missing_fields_with_notes(fake_llm):
    fake_llm[agent.EXTRACT] = json.dumps(PARSED, ensure_ascii=False)
    ad, notes = agent.extract("4분기 블록 퍼즐 신작 퀴즈 광고, 안드로이드, 저녁, 300만 원")
    assert ad["shape"] == "퀴즈형" and ad["budget"] == 3000000 and ad["rejoin_type"] == "NONE"
    assert ad["start_quarter"] == agent.current_quarter()
    assert any("재참여" in n for n in notes) and any("시작 분기" in n for n in notes)


def test_explanation_with_only_known_numbers_is_kept(fake_llm):
    fake_llm[agent.EXTRACT] = json.dumps(PARSED, ensure_ascii=False)
    fake_llm[agent.EXPLAIN] = "1위 매체부터 쓰면 좋아요."
    out = agent.plan("블록 퍼즐 신작")
    assert out["explanation_source"] == "llm" and out["rejected_numbers"] == []


def test_invented_number_falls_back_to_template(fake_llm):
    fake_llm[agent.EXTRACT] = json.dumps(PARSED, ensure_ascii=False)
    fake_llm[agent.EXPLAIN] = "전환율이 73.9%나 나올 거예요."
    out = agent.plan("블록 퍼즐 신작")
    assert out["explanation_source"] == "template" and "73.9" in out["rejected_numbers"]
    assert out["result"]["media"][0]["mda"] in out["explanation"]


def test_broken_json_still_returns_plan_with_defaults(fake_llm):
    fake_llm[agent.EXTRACT] = "죄송해요, 잘 모르겠어요"
    fake_llm[agent.EXPLAIN] = None
    out = agent.plan("새 광고 추천해 줘")
    assert out["parsed"]["shape"] == agent.DEFAULTS["shape"] and out["explanation_source"] == "template"


def test_particle_follows_final_consonant():
    assert agent.with_ro("오후") == "오후로" and agent.with_ro("저녁") == "저녁으로"
    assert agent.with_ro("전환율(CVR)") == "전환율(CVR)로" and agent.with_ro("없음(NONE)") == "없음(NONE)으로"
    assert agent.with_ro("커머스/유통") == "커머스/유통으로" and agent.with_ro("게임") == "게임으로"
