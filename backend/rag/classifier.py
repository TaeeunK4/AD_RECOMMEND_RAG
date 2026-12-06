"""검색 기반 산업군 분류.

1. 광고명을 정리해 이미 분류된 광고명 중 가장 비슷한 8개를 찾는다.
2. 유사도 가중 투표로 산업군을 정한다. 득표율이 신뢰도다.
3. 신뢰도가 낮을 때만 LLM에 비슷한 사례를 근거로 주고 다시 판단하게 한다 (호출 수를 줄이고 근거를 남긴다).
"""

from collections import defaultdict

from ads.models import ALL_INDUSTRIES
from rag import llm, store
from rag.embedder import get_embedder
from rag.text import clean_name

K = 8
LLM_THRESHOLD = 0.75

GUIDE = """광고명을 보고 실제 비즈니스 성격으로 산업군을 하나만 고르세요.
산업군: 금융/보험, 커머스/유통, 서비스, 게임, 교육/공공, 뷰티/헬스, F&B/식품, 가전/가구, 기타
- 게임용PC · 조립PC는 게임이 아니라 가전/가구
- 보드게임카페 · 방탈출은 게임이 아니라 서비스
- 자동차 매트 · 키링 · 필름 같은 부속품은 커머스/유통
- 법무법인 · 세무사는 서비스, 병원 · 위생용품은 뷰티/헬스
- 업체를 알 수 없으면 기타
산업군 이름만 출력하고 다른 말은 쓰지 마세요."""


class NoIndex(Exception):
    """광고명 색인이 없음."""


def _vote(neighbors: list[dict]) -> tuple[str, float, dict[str, float]]:
    votes = defaultdict(float)
    for n in neighbors:
        votes[n["metadata"]["industry"]] += max(n["similarity"], 0.0)
    total = sum(votes.values()) or 1.0
    best = max(votes, key=votes.get)
    return best, votes[best] / total, {k: round(v / total, 3) for k, v in sorted(votes.items(), key=lambda x: -x[1])}


def _parse(answer: str | None) -> str | None:
    if not answer:
        return None
    answer = answer.strip().strip("[]'\"` ")
    return next((label for label in ALL_INDUSTRIES if label in answer), None)


def _ask_llm(name: str, neighbors: list[dict] | None) -> str | None:
    prompt = f"광고명: {name}"
    if neighbors:
        examples = "\n".join(f"- {n['document']} → {n['metadata']['industry']} (유사도 {n['similarity']:.2f})"
                             for n in neighbors)
        prompt = f"비슷한 광고의 분류 사례:\n{examples}\n\n{prompt}"
    return _parse(llm.complete(GUIDE, prompt, max_tokens=20))


def classify(name: str, use_llm: bool = True) -> dict:
    cleaned = clean_name(name)
    neighbors = store.search(store.AD_NAMES, get_embedder().queries([cleaned])[0], K)
    if not neighbors:
        raise NoIndex("광고명 색인이 없습니다")
    industry, confidence, votes = _vote(neighbors)
    method = "knn"
    if use_llm and confidence < LLM_THRESHOLD and llm.enabled():
        judged = _ask_llm(cleaned, neighbors)
        if judged:
            industry, method = judged, "llm_rag"
    return {
        "name": name, "cleaned": cleaned, "industry": industry, "confidence": round(confidence, 3),
        "method": method, "votes": votes,
        "neighbors": [{"name": n["metadata"]["name"], "industry": n["metadata"]["industry"],
                       "similarity": n["similarity"]} for n in neighbors],
    }


def classify_zero_shot(name: str) -> str | None:
    """비교용: 검색 없이 LLM만으로 분류."""
    return _ask_llm(clean_name(name), None)
