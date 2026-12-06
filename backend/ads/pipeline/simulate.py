"""예산 배분 시뮬레이션.

신규 광고마다 14일 집행을 흉내 낸다. 매일 예산을 매체 12개에 나누고, 클릭 = 예산 / 클릭당 비용,
전환은 그 매체의 정답 전환율(집행 일차 감소 · 일별 잡음 포함)로 뽑는다. 목표는 같은 예산으로 전환을 최대로 얻는 것이다.
정책끼리 같은 난수를 써서(일별 잡음 · 클릭 · 전환) 운이 아니라 정책의 차이만 비교한다.

- uniform: 매일 12개 매체에 똑같이
- fixed: 예측으로 고른 상위 3개 매체에 고정
- explore: 첫 3일은 균등, 이후 관측 성과 상위 3개에 고정
- thompson: 예측을 사전분포로 두고 매일 관측으로 갱신, 각 매체가 최선일 확률만큼 예산 배분
- oracle: 정답 전환율을 아는 최적 배분 (비교 기준)
"""

import numpy as np
import pandas as pd

from ads.pipeline.predictor import Predictor, sigmoid
from ads.synth import DAY_DECAY, MEDIA, SD_DAY

DAYS = 14
DAILY_BUDGET = 100_000
EXPLORE_DAYS = 3
TOP_K = 3
SAMPLES = 300
POLICIES = ["uniform", "fixed", "explore", "thompson"]


def media_frame(ads: pd.DataFrame) -> pd.DataFrame:
    """광고마다 매체 12개 행 (예측 입력)"""
    rows = ads.loc[ads.index.repeat(len(MEDIA))].reset_index(drop=True)
    rows["mda"] = MEDIA * len(ads)
    rows["mda_shape"] = rows["mda"] + "|" + rows["shape"]
    return rows


def beta_prior(p: np.ndarray, sd_media: float) -> tuple[np.ndarray, np.ndarray]:
    """로짓 척도 표준편차를 같은 정도의 확신을 가진 Beta 분포로 바꾼다."""
    n = np.clip(1 / (sd_media ** 2 * p * (1 - p)), 2, 5000)
    return p * n, (1 - p) * n


def _shares(policy, day, prior_score, obs_t, obs_c, obs_cost, a, b, cpc_est, rng):
    m = len(prior_score)
    if policy == "uniform" or (policy == "explore" and day < EXPLORE_DAYS):
        return np.full(m, 1 / m)
    if policy == "fixed":
        top = np.argsort(-prior_score)[:TOP_K]
    elif policy == "explore":
        top = np.argsort(-(obs_t / np.maximum(obs_cost, 1)))[:TOP_K]
    else:
        draws = rng.beta(a, b, size=(SAMPLES, m)) / cpc_est
        return np.bincount(draws.argmax(1), minlength=m) / SAMPLES
    s = np.zeros(m)
    s[top] = 1 / TOP_K
    return s


def run_campaign(true_logit, true_cpc, prior_p, cpc_est, sd_media, seed):
    rng = np.random.default_rng(seed)
    m = len(true_logit)
    noise = rng.normal(0, SD_DAY, size=(DAYS, m))
    u_click = rng.random(size=(DAYS, m))                       # 정책끼리 같은 난수
    u_turn = rng.random(size=(DAYS, m))
    p_day = sigmoid(true_logit[None, :] - DAY_DECAY * np.arange(DAYS)[:, None] + noise)

    def spend(shares, d):
        clicks = np.floor(shares * DAILY_BUDGET / true_cpc + u_click[d])
        turns = np.floor(clicks * p_day[d] + u_turn[d])
        return clicks, np.minimum(turns, clicks)

    curves = {}
    best = np.argmax(sigmoid(true_logit) / true_cpc)
    oracle = np.zeros(m)
    oracle[best] = 1.0
    curves["oracle"] = np.cumsum([spend(oracle, d)[1].sum() for d in range(DAYS)])

    prior_score = prior_p / cpc_est
    a0, b0 = beta_prior(prior_p, sd_media)
    for policy in POLICIES:
        prng = np.random.default_rng(seed + 1)
        obs_t, obs_c, obs_cost = np.zeros(m), np.zeros(m), np.zeros(m)
        a, b, daily = a0.copy(), b0.copy(), []
        for d in range(DAYS):
            shares = _shares(policy, d, prior_score, obs_t, obs_c, obs_cost, a, b, cpc_est, prng)
            clicks, turns = spend(shares, d)
            obs_t += turns
            obs_c += clicks
            obs_cost += clicks * true_cpc
            a, b = a + turns, b + clicks - turns
            daily.append(turns.sum())
        curves[policy] = np.cumsum(daily)
    return curves


def simulate(ads: pd.DataFrame, predictor: Predictor, nb: dict, seeds: int = 5, log=print) -> list[dict]:
    """ads: 신규 광고 (truth 포함), nb: 광고 순서대로 비슷한 광고 추정값."""
    rows = media_frame(ads)
    nb_rows = {k: np.repeat(nb[k], len(MEDIA)) for k in ("resid", "wsum", "max_sim")}
    prior = sigmoid(predictor.predict_logit(rows, nb_rows)).reshape(len(ads), len(MEDIA))
    totals = {p: np.zeros(DAYS) for p in POLICIES + ["oracle"]}
    for i, ad in enumerate(ads.itertuples()):
        true_logit = np.array([ad.truth["logit"][mda] for mda in MEDIA])
        true_cpc = np.array([ad.truth["cpc"][mda] for mda in MEDIA])
        cpc_est = np.array([predictor.cpc_for(ad.shape, mda) for mda in MEDIA])
        for s in range(seeds):
            for policy, curve in run_campaign(true_logit, true_cpc, prior[i], cpc_est,
                                              predictor.unc.sd_media, seed=1000 * ad.key + s).items():
                totals[policy] += curve
    oracle = totals["oracle"][-1]
    out = []
    for policy in POLICIES:
        out.append({"policy": policy, "ratio": float(totals[policy][-1] / oracle),
                    "conversions": float(totals[policy][-1] / (len(ads) * seeds)),
                    "curve": [round(float(v / oracle), 4) for v in totals[policy]]})
        log(f"{policy}: 최적 대비 {out[-1]['ratio'] * 100:.1f}%")
    return out
