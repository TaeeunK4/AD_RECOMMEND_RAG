"""학습 결과 → 분석 문서 (Q&A 근거).

문서 하나가 한 주제(변수 하나의 검정, 군집 하나의 특징, 군집 하나의 모델 성능 …)만 다루게 나눠
검색했을 때 질문과 맞는 문서가 정확히 걸리게 한다. 숫자는 결과에서 그대로 옮긴다.
"""

import pandas as pd

from ads.models import TARGETS
from ads.pipeline.stats import TestResult
from ads.recommend import GOAL_LABEL, VAR_LABEL, WEIGHTS

METRIC = {"cvr": "CVR(전환율)", "eff": "EFF(1000원당 전환)", "ats": "ATS(목표 달성률)"}
TIME_KO = {"EARLY MORNING": "새벽", "MORNING": "오전", "AFTERNOON": "오후", "EVENING": "저녁"}
EFFECT_KO = {"VERY SMALL": "매우 작음", "SMALL": "작음", "MEDIUM": "중간", "LARGE": "큼"}


def doc(doc_id: str, kind: str, title: str, body: str) -> dict:
    return {"doc_id": doc_id, "kind": kind, "title": title, "body": body}


def overview(df: pd.DataFrame, n_ads: int) -> dict:
    return doc("overview", "data", "데이터 개요",
               f"분석 데이터는 광고 {n_ads:,}건의 매체별 일 성과 {len(df):,}행입니다. 실제 광고 데이터와 같은 구조로 만든 "
               f"가상 데이터입니다. 성과 지표는 CVR(전환/클릭), EFF(광고비 1000원당 전환 수), ATS(목표 전환 대비 실제 전환)입니다. "
               f"전체 평균은 CVR {df['cvr'].mean():.3f}, EFF {df['eff'].mean():.2f}, ATS {df['ats'].mean():.3f}입니다.")


def test_docs(results: list[TestResult], kept: list[str]) -> list[dict]:
    docs = []
    for iv in VAR_LABEL:
        rs = [r for r in results if r.iv == iv]
        lines = [f"{METRIC[r.dv]}: {r.method}, p={r.p_value:.2g}, {r.effect_size_type}={r.effect_size:.3f}"
                 f"(효과 {EFFECT_KO[r.effect_label]})" for r in rs]
        if iv in kept:
            verdict = "세 지표 모두에서 의미 있는 차이가 있어 조합 라벨과 군집을 만드는 데 사용했습니다."
        else:
            weak = [METRIC[r.dv] for r in rs if not r.meaningful]
            verdict = (f"{', '.join(weak)}에서는 차이가 없거나 효과가 매우 작아, 조합 라벨에서 제외했습니다. "
                       f"그래서 추천에서 군집을 고를 때 {VAR_LABEL[iv]}은(는) 쓰지 않습니다.")
        docs.append(doc(f"test-{iv}", "test", f"{VAR_LABEL[iv]} 가설 검정 결과",
                        f"{VAR_LABEL[iv]}에 따라 성과가 달라지는지 검정했습니다. " + "; ".join(lines) + ". " + verdict))
    return docs


def labeling_doc(kept: list[str], info: dict) -> dict:
    names = ", ".join(VAR_LABEL[v] for v in kept)
    return doc("labeling", "cluster", "조합 라벨과 군집 수",
               f"검정을 통과한 변수({names})의 값 조합마다 라벨을 붙여 {info['n_labels']}개 라벨을 만들었습니다. "
               f"이 중 데이터가 {info['min_rows']}행 이상인 {info['n_reliable_labels']}개 라벨의 평균 성과로 GMM 군집을 만들었고, "
               f"BIC가 가장 작은 {info['n_clusters']}개 군집을 골랐습니다. 군집 번호는 평균 CVR이 낮은 순서입니다. "
               f"데이터가 부족한 조합은 효과가 작은 변수부터 빼서 가장 가까운 조합의 군집으로 추천합니다.")


def cluster_docs(profiles: list[dict]) -> list[dict]:
    docs = []
    for p in profiles:
        tops = "; ".join(f"{VAR_LABEL[k]}은(는) {', '.join(v)}" for k, v in p["top_values"].items())
        docs.append(doc(f"cluster-{p['cluster']}", "cluster", f"군집 {p['cluster']} 특징",
                        f"군집 {p['cluster']}은(는) {p['summary']}인 그룹입니다. 라벨 {p['n_labels']}개, {p['n_rows']:,}행이며 "
                        f"평균 CVR {p['avg_cvr']:.3f}, EFF {p['avg_eff']:.2f}, ATS {p['avg_ats']:.3f}입니다. "
                        f"많이 속한 조건은 {tops}입니다."))
    return docs


def model_docs(models: list[dict], preds: pd.DataFrame) -> list[dict]:
    docs = []
    for cluster in sorted({m["cluster"] for m in models}):
        ms = [m for m in models if m["cluster"] == cluster]
        perf = "; ".join(
            f"{METRIC[m['target']]} 검증 RMSE {m['rmse_val']:.4f}(평균값 예측 {m['rmse_baseline']:.4f}, "
            f"{(1 - m['rmse_val'] / m['rmse_baseline']) * 100:.0f}% 개선)" if m["rmse_baseline"] else
            f"{METRIC[m['target']]} 값이 하나뿐이라 상수로 대체" for m in ms)
        p = preds[preds["cluster"] == cluster]
        best = []
        for t in TARGETS:
            by_shape = p.groupby("shape")[f"pred_{t}"].mean().sort_values(ascending=False)
            by_time = p.groupby("start_time")[f"pred_{t}"].mean().sort_values(ascending=False)
            best.append(f"{METRIC[t]} 예측이 가장 높은 광고 형태는 {by_shape.index[0]}, 시작 시간은 {TIME_KO[by_time.index[0]]}")
        docs.append(doc(f"model-{cluster}", "model", f"군집 {cluster} 예측 모델과 조건별 영향",
                        f"군집 {cluster}에서 광고 형태 · 매체 · 시작 시간으로 성과를 예측하는 CatBoost 모델 성능: {perf}. "
                        + "; ".join(best) + "."))
    return docs


def scoring_doc() -> dict:
    w = "; ".join(f"{GOAL_LABEL[g]} 목표이면 " + ", ".join(f"{METRIC[t]} {v}" for t, v in ws.items())
                  for g, ws in WEIGHTS.items())
    return doc("scoring", "scoring", "추천 점수 계산 방식",
               "추천은 고른 광고 조건의 군집에서, 그 군집에 실제로 있었던 광고 형태 · 매체 · 시작 시간 조합의 예측값으로 점수를 매깁니다. "
               "세 지표의 예측값을 군집 안에서 0~100으로 맞춘 뒤 가중합합니다. 가중치는 " + w + "입니다. "
               "상위 3개 조합은 점수 비율대로 예산을 나눕니다. 순위가 높다는 것은 같은 군집 안의 다른 조합보다 "
               "목표 지표의 예측값이 상대적으로 높다는 뜻입니다.")


def classifier_doc(evals: list[dict]) -> dict:
    name = {"knn": "검색 투표", "llm_rag": "검색 + LLM", "llm_zero": "LLM 단독"}
    parts = "; ".join(f"{name[e['method']]} 정확도 {e['accuracy'] * 100:.1f}%, macro F1 {e['macro_f1']:.3f}" for e in evals)
    return doc("classifier", "classifier", "산업군 분류 정확도",
               f"광고명으로 산업군 9종을 분류합니다. 정답이 있는 평가용 광고 {evals[0]['n']}건으로 측정한 결과: {parts}. "
               "검색 투표는 이미 분류된 비슷한 광고명 8개의 유사도 가중 투표이고, 득표율이 낮을 때만 LLM이 비슷한 사례를 근거로 다시 판단합니다.")
