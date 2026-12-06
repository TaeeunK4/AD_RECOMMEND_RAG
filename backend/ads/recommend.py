"""집행 조건 추천.

광고 조건으로 군집을 고르고, 군집의 조건별 예측을 0~100으로 맞춘 뒤 목표 지표에 0.5, 나머지에 0.25씩 가중합한다.
데이터가 부족한 조합은 효과가 작은 변수부터 빼서 가장 가까운 군집을 쓰고 그 사실을 알린다.
"""

from collections import Counter

import pandas as pd
from django.db.models import Avg

from ads.models import ClusterProfile, HypothesisTest, MasterLabel, PipelineRun, Prediction

WEIGHTS = {"cvr": {"cvr": 0.5, "eff": 0.25, "ats": 0.25},
           "eff": {"cvr": 0.25, "eff": 0.5, "ats": 0.25},
           "ats": {"cvr": 0.25, "eff": 0.25, "ats": 0.5}}
GOAL_LABEL = {"cvr": "전환율(CVR)", "eff": "비용 효율(1000원당 전환)", "ats": "목표 달성률(ATS)"}
VAR_LABEL = {"industry": "산업군", "os_type": "OS", "start_quarter": "시작 분기",
             "rejoin_type": "재참여 유형", "limit_type": "한도 유형"}


class NotReady(Exception):
    """학습 결과가 없음 (python manage.py bootstrap 필요)."""


def _effect_order(kept: list[str]) -> list[str]:
    """효과 크기 평균이 작은 변수부터 (조합을 넓힐 때 먼저 뺀다)."""
    eff = dict(HypothesisTest.objects.filter(iv__in=kept).values_list("iv").annotate(Avg("effect_size")))
    return sorted(kept, key=lambda v: eff.get(v, 0))


def find_cluster(conditions: dict, kept: list[str]) -> tuple[int, dict, list[str]]:
    """(군집, 실제로 쓴 조합, 안내 문장)"""
    target = {v: conditions[v] for v in kept}
    labels = list(MasterLabel.objects.exclude(cluster=None).values("combo", "cluster", "n_rows"))
    exact = [l for l in labels if l["combo"] == target]
    if exact:
        return exact[0]["cluster"], target, []

    notes, used = [], dict(target)
    for var in _effect_order(kept):
        used.pop(var)
        dropped = [VAR_LABEL[v] for v in target if v not in used]
        matches = [l for l in labels if all(l["combo"][k] == val for k, val in used.items())]
        if matches:
            votes = Counter()
            for l in matches:
                votes[l["cluster"]] += l["n_rows"]
            notes.append(f"이 조건 조합은 데이터가 부족해, 영향이 작은 {', '.join(dropped)} 조건을 빼고 "
                         f"가장 가까운 조합 {len(matches)}개의 군집으로 추천했습니다.")
            return votes.most_common(1)[0][0], used, notes
    raise NotReady("군집이 없습니다")


def _scaled(col: pd.Series) -> pd.Series:
    lo, hi = col.min(), col.max()
    return pd.Series(50.0, index=col.index) if hi == lo else (col - lo) / (hi - lo) * 100


def score(preds: pd.DataFrame, goal: str) -> pd.DataFrame:
    out = preds.copy()
    for t in ("cvr", "eff", "ats"):
        out[f"{t}_scaled"] = _scaled(out[f"pred_{t}"])
    out["score"] = sum(out[f"{t}_scaled"] * w for t, w in WEIGHTS[goal].items())
    return out.sort_values("score", ascending=False).reset_index(drop=True)


def recommend(conditions: dict, goal: str = "cvr", budget: int | None = None, top_n: int = 10) -> dict:
    run = PipelineRun.objects.order_by("-id").first()
    if run is None:
        raise NotReady("학습 결과가 없습니다")
    cluster, used, notes = find_cluster(conditions, run.kept_variables)
    ignored = [VAR_LABEL[v] for v in conditions if v in VAR_LABEL and v not in run.kept_variables]
    if ignored:
        notes.append(f"{', '.join(ignored)}은(는) 가설 검정에서 성과 차이가 의미 있지 않아 군집을 고를 때 쓰지 않았습니다.")

    preds = pd.DataFrame(Prediction.objects.filter(cluster=cluster).values(
        "shape", "mda", "start_time", "pred_cvr", "pred_eff", "pred_ats"))
    ranked = score(preds, goal).head(top_n)
    ranked.insert(0, "rank", range(1, len(ranked) + 1))
    top3 = ranked.head(3).copy()
    top3["share"] = top3["score"] / top3["score"].sum() * 100
    if budget:
        top3["budget"] = (top3["share"] / 100 * budget).round(-3).astype(int)

    profile = ClusterProfile.objects.get(cluster=cluster)
    return {
        "goal": goal, "goal_label": GOAL_LABEL[goal], "weights": WEIGHTS[goal],
        "cluster": {"id": cluster, "summary": profile.summary, "n_rows": profile.n_rows,
                    "avg_cvr": profile.avg_cvr, "avg_eff": profile.avg_eff, "avg_ats": profile.avg_ats},
        "matched_conditions": used, "notes": notes,
        "top3": top3.round(4).to_dict("records"),
        "top10": ranked.round(4).to_dict("records"),
    }
