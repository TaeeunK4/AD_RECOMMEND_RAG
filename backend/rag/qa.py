"""분석 결과 Q&A.

학습 결과로 만든 분석 문서(예측 방법 비교 · 범위 검증 · 예산 배분 · 검정 · 분류 평가)에서 질문과 가까운 문서를 찾아 답한다.
- LLM이 있으면 찾은 문서만 근거로 답하게 한다. 모델이 문장 끝에 단 문서 번호로 실제 쓴 근거만 출처로 고르고,
  답에서는 번호를 지워 자연스러운 문장만 남긴다.
- LLM이 없거나 실패하면 찾은 문서를 그대로 보여 준다.
- 가까운 문서가 없으면 지어내지 않고 답할 수 없다고 말한다. 유사도만으로 거르지 못한 질문은 LLM이 문서 밖 내용이라고 답한다.
"""

import re

from rag import llm, store
from rag.embedder import get_embedder

K = 4
MIN_SIMILARITY = 0.82            # e5 유사도는 무관한 문장도 0.75~0.8이 나와 기준을 높게 잡는다
MAX_GAP = 0.04                   # 가장 가까운 문서와 차이가 큰 문서는 근거에서 뺀다
NOT_FOUND = "분석 문서에는 그 내용이 없어요."
CITATION = re.compile(r"\s*\[([\w-]+)\]")

SYSTEM = f"""너는 광고 성과 분석 결과를 설명해 주는 동료야.
아래 [문서]에 있는 내용만 근거로 한국어 해요체로 2~4문장 답해.
- 딱딱한 보고서 말투(~습니다, ~됩니다) 대신 편하게 설명하듯 "~예요", "~했어요"로 써.
- 숫자는 꼭 필요한 것만 쓰고, 통계 용어는 쉬운 말로 풀어 줘.
- 근거로 쓴 문장 끝에 문서 번호를 [doc_id] 형태로 붙여. 이 번호는 화면에서 지워지니 문장 안에서 문서를 언급하지 마.
- 문서로 답할 수 없는 질문이면 "{NOT_FOUND}"라고만 답해."""


def strip_citations(text: str) -> tuple[str, set[str]]:
    """(번호를 지운 답, 인용한 문서 번호)"""
    cited = set(CITATION.findall(text))
    clean = CITATION.sub("", text)
    clean = re.sub(r"[ \t]+([.,!?])", r"\1", clean)
    return re.sub(r"[ \t]{2,}", " ", clean).strip(), cited


def ask(question: str, context: str = "") -> dict:
    query = f"{context} {question}".strip()
    found = store.search(store.REPORT_DOCS, get_embedder().queries([query])[0], K)
    top = found[0]["similarity"] if found else 0
    hits = [h for h in found if h["similarity"] >= MIN_SIMILARITY and h["similarity"] >= top - MAX_GAP]
    sources = [{"doc_id": h["id"], "title": h["metadata"]["title"], "similarity": h["similarity"],
                "excerpt": h["document"]} for h in hits]
    if not hits:
        return {"answer": "관련된 분석 문서를 못 찾았어요. 예측 방법 · 80% 범위 · 예산 배분 · 검정 · 분류에 대해 물어봐 주세요.",
                "sources": [], "method": "none"}

    docs = "\n\n".join(f"[{h['id']}] {h['metadata']['title']}\n{h['document']}" for h in hits)
    answer = llm.complete(SYSTEM, f"[문서]\n{docs}\n\n[질문]\n{question}", max_tokens=500)
    if answer:
        text, cited = strip_citations(answer)
        if NOT_FOUND in text:
            return {"answer": NOT_FOUND, "sources": [], "method": "llm"}
        used = [s for s in sources if s["doc_id"] in cited] or sources
        return {"answer": text, "sources": used, "method": "llm"}
    return {"answer": "지금은 LLM 없이 가장 가까운 분석 문서를 보여 드려요.", "sources": sources, "method": "retrieval"}
