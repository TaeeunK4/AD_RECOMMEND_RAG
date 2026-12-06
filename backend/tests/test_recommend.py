import pandas as pd
import pytest

from ads.models import MasterLabel, PipelineRun
from ads.recommend import WEIGHTS, find_cluster, recommend, score

pytestmark = pytest.mark.django_db
COND = {"industry": "게임", "os_type": "ANDROID", "start_quarter": "4Q", "rejoin_type": "NONE",
        "limit_type": "LIMITED"}


def test_score_weights_goal_metric_double():
    preds = pd.DataFrame({"pred_cvr": [0.1, 0.9], "pred_eff": [5.0, 1.0], "pred_ats": [0.5, 0.5]})
    by_cvr, by_eff = score(preds, "cvr"), score(preds, "eff")
    assert by_cvr.iloc[0]["pred_cvr"] == 0.9                 # CVR 0.5 vs EFF 0.25
    assert by_eff.iloc[0]["pred_eff"] == 5.0
    assert all(abs(sum(w.values()) - 1) < 1e-9 for w in WEIGHTS.values())


def test_recommend_returns_ranked_top3_with_budget():
    res = recommend(COND, goal="cvr", budget=1_000_000)
    scores = [r["score"] for r in res["top10"]]
    assert scores == sorted(scores, reverse=True) and len(res["top3"]) == 3
    assert abs(sum(r["share"] for r in res["top3"]) - 100) < 0.01
    assert sum(r["budget"] for r in res["top3"]) == pytest.approx(1_000_000, abs=3000)
    assert any("재참여" in n for n in res["notes"])            # 검정에서 빠진 조건 안내


def test_missing_combo_falls_back_with_notice():
    kept = PipelineRun.objects.latest("id").kept_variables
    target = MasterLabel.objects.exclude(cluster=None).first()
    target.cluster = None
    target.save()
    cond = {**COND, **target.combo}
    cluster, used, notes = find_cluster(cond, kept)
    assert cluster is not None and notes and len(used) < len(kept)
