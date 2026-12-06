"""분석 결과 Q&A.

학습 결과로 만든 분석 문서(검정 · 군집 · 모델 성능 · 점수 방식 · 분류 평가)에서 질문과 가까운 문서를 찾아 답한다.
- LLM이 있으면 찾은 문서만 근거로 답하게 하고, 쓴 문서 번호를 출처로 붙인다.
- LLM이 없거나 실패하면 찾은 문서를 그대로 보여 준다.
- 가까운 문서가 없으면 지어내지 않고 답할 수 없다고 말한다. 유사도만으로 거르지 못한 질문은 LLM이 문서 밖 내용이라고 답한다.
"""

import re

from rag import llm, store
from rag.embedder import get_embedder

K = 4
MIN_SIMILARITY = 0.82            # e5 유사도는 무관한 문장도 0.75~0.8이 나와 기준을 높게 잡는다
MAX_GAP = 0.04                   # 가장 가까운 문서와 차이가 큰 문서는 근거에서 뺀다

SYSTEM = """당신은 광고 성과 분석 결과를 설명하는 도우미입니다.
아래 [문서]에 있는 내용만 근거로 한국어로 3~5문장 답하세요.
문장마다 근거 문서 번호를 [doc_id] 형태로 붙이세요.
문서로 답할 수 없는 내용이면 "분석 문서에서 확인할 수 없습니다."라고만 답하세요."""


def ask(question: str, context: str = "") -> dict:
    query = f"{context} {question}".strip()
    found = store.search(store.REPORT_DOCS, get_embedder().queries([query])[0], K)
    top = found[0]["similarity"] if found else 0
    hits = [h for h in found if h["similarity"] >= MIN_SIMILARITY and h["similarity"] >= top - MAX_GAP]
    sources = [{"doc_id": h["id"], "title": h["metadata"]["title"], "similarity": h["similarity"],
                "excerpt": h["document"]} for h in hits]
    if not hits:
        return {"answer": "관련 분석 문서를 찾지 못했습니다. 질문을 군집 · 검정 · 모델 · 추천 점수 중심으로 바꿔 보세요.",
                "sources": [], "method": "none"}

    docs = "\n\n".join(f"[{h['id']}] {h['metadata']['title']}\n{h['document']}" for h in hits)
    answer = llm.complete(SYSTEM, f"[문서]\n{docs}\n\n[질문]\n{question}", max_tokens=500)
    if answer:
        cited = set(re.findall(r"\[([\w-]+)\]", answer))
        used = [s for s in sources if s["doc_id"] in cited] or sources
        return {"answer": answer, "sources": used, "method": "llm"}
    return {"answer": "LLM 없이 가장 관련 있는 분석 문서를 보여 드립니다.", "sources": sources, "method": "retrieval"}
