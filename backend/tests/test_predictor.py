"""예측 · 시뮬레이션 부품. DB 없이 작은 입력으로 확인한다."""

import numpy as np
import pandas as pd

from ads.pipeline import predictor as pr
from ads.pipeline import simulate as sim


def test_neighbor_pool_excludes_self_and_trusts_close_names():
    emb = np.eye(3)
    pool = pr.NeighborPool(ids=np.array([1, 2, 3]), emb=emb, resid=np.array([1.0, -1.0, 0.0]), tau=0.02, lam=0.5)
    near = pool.estimate(np.array([[1.0, 0, 0]]))
    assert near["resid"][0] > 0.5 and near["max_sim"][0] == 1.0
    own = pool.estimate(emb[:1], q_ids=np.array([1]))
    assert own["max_sim"][0] < 1.0 and abs(own["resid"][0]) < 0.1          # 자기 자신은 빼면 근거가 없다


def test_metrics_weight_by_clicks_and_count_top_media():
    df = pd.DataFrame({"ad_id": [1, 1, 1], "mda": ["M01", "M02", "M03"], "clicks": [100, 100, 100],
                       "turns": [50, 20, 10]})
    df["cvr"] = df["turns"] / df["clicks"]
    m = pr.metrics(df, np.array([0.5, 0.2, 0.1]))
    assert m["rmse"] < 1e-9 and m["top1"] == 1.0
    assert pr.metrics(df, np.array([0.1, 0.2, 0.5]))["top1"] == 0.0


def test_campaign_oracle_beats_uniform_and_is_reproducible():
    true_logit = np.array([-2.0, -1.0, 0.5] + [-1.5] * 9)
    cpc = np.full(12, 50.0)
    prior = np.full(12, 0.2)
    a = sim.run_campaign(true_logit, cpc, prior, cpc, 0.3, seed=1)
    b = sim.run_campaign(true_logit, cpc, prior, cpc, 0.3, seed=1)
    assert a["oracle"][-1] > a["uniform"][-1]
    assert a["thompson"][-1] > a["uniform"][-1]                           # 성과를 보고 좋은 매체로 옮겨 간다
    assert all((a[k] == b[k]).all() for k in a)


def test_beta_prior_matches_requested_certainty():
    a, b = sim.beta_prior(np.array([0.3]), 0.2)
    assert a[0] / (a[0] + b[0]) == 0.3 and a[0] + b[0] > 50
