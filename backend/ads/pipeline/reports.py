"""학습 결과 → 분석 문서 (Q&A 근거).

문서 하나가 한 주제(변수 하나의 검정, 방법 비교, 범위 검증, 예산 배분 …)만 다루게 나눠
검색했을 때 질문과 맞는 문서가 정확히 걸리게 한다. 숫자는 결과에서 그대로 옮긴다.
"""

import pandas as pd

from ads.pipeline.stats import TestResult

VAR_LABEL = {"industry": "산업군", "os_type": "OS", "start_quarter": "시작 분기", "rejoin_type": "재참여 유형",
             "limit_type": "한도 유형"}
METRIC = {"cvr": "CVR(전환율)", "eff": "EFF(1000원당 전환)", "ats": "ATS(목표 달성률)"}
EFFECT_KO = {"VERY SMALL": "매우 작음", "SMALL": "작음", "MEDIUM": "중간", "LARGE": "큼"}
METHOD_KO = {"mean": "전체 평균", "table": "광고 형태 × 매체 평균표", "glm": "로지스틱 회귀",
             "glm_nb": "로지스틱 회귀 + 비슷한 광고 보정", "catboost": "CatBoost"}
SUBSET_KO = {"all": "신규 광고 전체", "seen": "재집행 광고(과거에 같은 상품이 있었던 광고)",
             "unseen": "신상품 광고(처음 보는 상품)"}
POLICY_KO = {"uniform": "균등 배분", "fixed": "예측 상위 3개 고정", "explore": "3일 탐색 후 고정",
             "thompson": "Thompson sampling"}


def doc(doc_id: str, kind: str, title: str, body: str) -> dict:
    return {"doc_id": doc_id, "kind": kind, "title": title, "body": body}


def overview(df: pd.DataFrame, n_ads: int, s: dict) -> dict:
    return doc("overview", "data", "데이터 개요",
               f"분석 데이터는 광고 {n_ads:,}건의 매체별 일 성과 {len(df):,}행이고, 실제 광고 데이터와 같은 구조로 만든 가상 데이터입니다. "
               f"성과 지표는 CVR(전환/클릭), EFF(광고비 1000원당 전환 수), ATS(목표 전환 대비 실제 전환)입니다. "
               f"시작일 순으로 앞 80%인 {s['n_past']:,}건을 과거 광고로 학습에 쓰고, 뒤 20%인 {s['n_new']:,}건을 신규 광고로 평가했습니다. "
               f"신규 광고 중 {s['n_seen']}건은 과거에 같은 상품을 집행한 적이 있는 재집행 광고이고, {s['n_unseen']}건은 처음 보는 신상품입니다.")


def method_doc(s: dict) -> dict:
    return doc("method", "method", "추천 방식",
               "추천은 새 광고가 매체 12개에서 각각 전환율이 얼마나 나올지 예측해 순위를 매깁니다. "
               "먼저 광고 속성(산업군 · OS · 시작 분기 · 시작 시간 · 광고 형태)과 매체, 매체와 광고 형태의 궁합으로 로지스틱 회귀 예측을 냅니다. "
               "그다음 광고명이 비슷한 과거 광고 10개를 찾아, 그 광고들이 같은 조건의 평균 예측보다 얼마나 잘 됐는지를 유사도로 가중 평균해 더합니다. "
               "같은 상품을 다시 집행하는 광고라면 과거 성과가 그대로 반영되고, 비슷한 광고가 없으면 회귀 예측에 가깝게 남습니다. "
               f"예측에는 80% 범위를 함께 보여 줍니다. 범위는 과거 광고 교차 검증 오차로 정했고, 광고 공통 오차(표준편차 "
               f"근거 있음 {s['sd_shared']['supported']:.2f}, 근거 없음 {s['sd_shared']['unsupported']:.2f})와 매체별 오차({s['sd_media']:.2f}, 로짓 척도)로 나눴습니다. "
               "예산 비중은 각 매체가 최선일 확률로 나눈 첫날 배분안이고, 집행하면서 성과가 들어오면 매일 다시 나누는 것을 전제로 합니다.")


def test_docs(results: list[TestResult], kept: list[str]) -> list[dict]:
    docs = []
    for iv in VAR_LABEL:
        rs = [r for r in results if r.iv == iv]
        lines = [f"{METRIC[r.dv]}: {r.method}, p={r.p_value:.2g}, {r.effect_size_type}={r.effect_size:.3f}"
                 f"(효과 {EFFECT_KO[r.effect_label]})" for r in rs]
        if iv in kept:
            verdict = "세 지표 모두에서 의미 있는 차이가 있었습니다."
        else:
            weak = [METRIC[r.dv] for r in rs if not r.meaningful]
            verdict = f"{', '.join(weak)}에서는 차이가 없거나 효과가 매우 작았습니다."
        verdict += " 추천 모델에는 광고 속성을 모두 넣고, 효과가 작은 변수는 모델이 작게 반영합니다."
        docs.append(doc(f"test-{iv}", "test", f"{VAR_LABEL[iv]} 가설 검정 결과",
                        f"{VAR_LABEL[iv]}에 따라 성과가 달라지는지 검정했습니다. " + "; ".join(lines) + ". " + verdict))
    return docs


def eval_docs(evals: list[dict], chosen: str, s: dict) -> list[dict]:
    docs = []
    for subset in ("all", "seen", "unseen"):
        es = [e for e in evals if e["subset"] == subset]
        if not es:
            continue
        lines = "; ".join(f"{METHOD_KO[e['method']]} RMSE {e['rmse']:.4f}, 로그 손실 {e['logloss']:.4f}"
                          + (f", 매체 1순위 적중률 {e['top1'] * 100:.0f}%" if e["top1"] is not None else "") for e in es)
        best = min(es, key=lambda e: e["rmse"])
        docs.append(doc(f"eval-{subset}", "eval", f"{SUBSET_KO[subset]} 예측 성능",
                        f"{SUBSET_KO[subset]} {es[0]['n_ads']}건, 광고 × 매체 {es[0]['n_cells']}칸의 전환율을 예측했습니다. "
                        f"{lines}. 이 묶음에서 RMSE가 가장 낮은 방법은 {METHOD_KO[best['method']]}입니다."))
    chosen_all = next(e for e in evals if e["method"] == chosen and e["subset"] == "all")
    cov = {e["subset"]: e.get("coverage") for e in evals if e["method"] == chosen}
    docs.append(doc("choice", "eval", "서비스에 쓰는 예측 방법과 범위 검증",
                    f"신규 광고 전체에서 RMSE가 가장 낮은 방법보다 2% 넘게 나쁘지 않은 방법 중 가장 단순한 {METHOD_KO[chosen]}을(를) 서비스에 씁니다. "
                    f"이 방법의 신규 광고 RMSE는 {chosen_all['rmse']:.4f}입니다. 80% 범위에 실제 전환율이 들어간 비율은 "
                    + ", ".join(f"{SUBSET_KO[k].split('(')[0]} {v * 100:.0f}%" for k, v in cov.items() if v is not None)
                    + "입니다."))
    return docs


def policy_doc(policies: list[dict], s: dict) -> dict:
    lines = "; ".join(f"{POLICY_KO[p['policy']]} {p['ratio'] * 100:.1f}%" for p in sorted(policies, key=lambda p: -p["ratio"]))
    return doc("policy", "policy", "예산 배분 시뮬레이션 결과",
               f"신규 광고 {s['n_new']}건마다 하루 {s['budget']['daily']:,}원씩 {s['budget']['days']}일 집행을 시뮬레이션하고, "
               f"정답 전환율을 아는 최적 배분이 얻는 전환 수 대비 몇 %를 얻는지 비교했습니다(시드 5개 평균). {lines}. "
               f"가장 좋은 정책은 {POLICY_KO[s['best_policy']]}입니다. 정답 전환율은 가상 데이터라서 알 수 있고, 실제 서비스에서는 이런 비교를 할 수 없습니다.")


def classifier_doc(evals: list[dict]) -> dict:
    name = {"knn": "검색 투표", "llm_rag": "검색 + LLM", "llm_zero": "LLM 단독"}
    parts = "; ".join(f"{name[e['method']]} 정확도 {e['accuracy'] * 100:.1f}%, macro F1 {e['macro_f1']:.3f} ({e['n']}건)"
                      for e in evals)
    return doc("classifier", "classifier", "산업군 분류 정확도",
               f"광고명으로 산업군 9종을 분류합니다. 학습에 없던 상품 이름의 광고로 측정한 결과: {parts}. "
               "검색 투표는 이미 분류된 비슷한 광고명 8개의 유사도 가중 투표이고, 득표율이 낮을 때만 LLM이 비슷한 사례를 근거로 다시 판단합니다.")
