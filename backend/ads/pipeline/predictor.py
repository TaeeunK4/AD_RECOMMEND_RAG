"""신규 광고의 매체별 전환율 예측. 광고 × 매체 칸(cell) 단위로 학습하고 평가한다.

- mean / table: 전체 평균, 광고 형태 × 매체 평균표 (기준선)
- glm: 광고 속성 + 매체 + 매체 × 광고 형태 로지스틱 회귀
- glm_nb: glm + 비슷한 광고 보정. 광고명이 비슷한 과거 광고들이 회귀 예측보다 얼마나 잘 됐는지(로짓 잔차)를
  유사도 가중 평균해 더한다. 같은 상품의 재집행이면 가중치가 크고, 처음 보는 상품이면 작아 회귀 예측에 가깝게 남는다.
- catboost: 회귀 예측과 비슷한 광고 잔차를 입력으로 함께 쓰는 부스팅 (비교용)

불확실성은 과거 광고의 교차 검증 잔차에서 광고 공통 부분과 매체별 부분으로 나눠 추정한다.
광고 공통 부분은 모든 매체를 같이 움직이므로 매체 순위에는 영향이 없다.
"""

from dataclasses import dataclass, field

import numpy as np
import pandas as pd
from scipy.sparse import vstack
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import GroupKFold
from sklearn.preprocessing import OneHotEncoder

from ads.models import AD_FEATURES

CAT = AD_FEATURES + ["mda", "mda_shape"]
EPS = 0.5
Z80 = 1.2816
K_NEIGHBORS = 10
TAUS = (0.01, 0.02, 0.05)          # 유사도 → 가중치 온도 (과거 광고 교차 검증으로 고른다)
LAMBDAS = (0.25, 0.5, 1.0, 2.0)    # 이웃이 적을 때 0 쪽으로 당기는 세기
SUPPORT_SIM = 0.93                 # 이 이상 비슷한 과거 광고가 있으면 "근거 있음"으로 불확실성을 따로 잰다
METHODS = ["mean", "table", "glm", "glm_nb", "catboost"]
SIMPLICITY = {m: i for i, m in enumerate(METHODS)}


def sigmoid(x):
    return 1 / (1 + np.exp(-x))


def emp_logit(turns, clicks):
    return np.log((turns + EPS) / (clicks - turns + EPS))


def cells(reports: pd.DataFrame, ads: pd.DataFrame) -> pd.DataFrame:
    """일별 성과 → 광고 × 매체 합계 + 광고 속성"""
    g = reports.groupby(["ad_id", "mda"], as_index=False)[["clicks", "turns", "adv_cost"]].sum()
    g = g.merge(ads, left_on="ad_id", right_on="key", how="left")
    g["mda_shape"] = g["mda"] + "|" + g["shape"]
    g["cvr"] = g["turns"] / g["clicks"]
    return g


# ── 기준선과 회귀 ──

def table_predict(train: pd.DataFrame, target: pd.DataFrame) -> np.ndarray:
    overall = train["turns"].sum() / train["clicks"].sum()
    by_mda = train.groupby("mda")[["turns", "clicks"]].sum()
    by_ms = train.groupby(["shape", "mda"])[["turns", "clicks"]].sum()
    p_m = (by_mda["turns"] / by_mda["clicks"]).to_dict()
    p_ms = (by_ms["turns"] / by_ms["clicks"]).to_dict()
    return np.array([p_ms.get((s, m), p_m.get(m, overall)) for s, m in zip(target["shape"], target["mda"])])


class GLM:
    def __init__(self, C: float = 1.0):
        self.C = C

    def fit(self, df: pd.DataFrame) -> "GLM":
        self.enc = OneHotEncoder(handle_unknown="ignore")
        x = self.enc.fit_transform(df[CAT].astype(str))
        w = np.r_[df["turns"].values, (df["clicks"] - df["turns"]).values].astype(float)
        y = np.r_[np.ones(len(df)), np.zeros(len(df))]
        keep = w > 0
        self.model = LogisticRegression(C=self.C, max_iter=3000).fit(vstack([x, x])[keep], y[keep], sample_weight=w[keep])
        return self

    def logit(self, df: pd.DataFrame) -> np.ndarray:
        return self.model.decision_function(self.enc.transform(df[CAT].astype(str)))


def ad_residuals(df: pd.DataFrame, pred_logit: np.ndarray) -> pd.Series:
    """광고별 로짓 잔차 (클릭 가중 평균). 광고가 같은 조건 평균보다 얼마나 잘 됐는지."""
    e = (emp_logit(df["turns"], df["clicks"]) - pred_logit) * df["clicks"]
    return e.groupby(df["ad_id"]).sum() / df["clicks"].groupby(df["ad_id"]).sum()


# ── 비슷한 광고 ──

@dataclass
class NeighborPool:
    ids: np.ndarray                 # 과거 광고 key
    emb: np.ndarray                 # 정규화된 광고명 임베딩
    resid: np.ndarray               # 광고별 잔차
    tau: float = 0.02
    lam: float = 0.5

    def estimate(self, q_emb: np.ndarray, q_ids: np.ndarray | None = None) -> dict:
        sims = q_emb @ self.emb.T
        if q_ids is not None:
            sims[q_ids[:, None] == self.ids[None, :]] = -1.0          # 자기 자신 제외
        k = min(K_NEIGHBORS, sims.shape[1])
        top = np.argsort(-sims, axis=1)[:, :k]
        s = np.take_along_axis(sims, top, axis=1)
        w = np.exp((s - 1) / self.tau)
        r = self.resid[top]
        return {"resid": (w * r).sum(1) / (w.sum(1) + self.lam), "wsum": w.sum(1), "max_sim": s[:, 0],
                "top": top, "sims": s, "weights": w}


# ── 평가 지표 ──

def metrics(df: pd.DataFrame, p: np.ndarray) -> dict:
    p = np.clip(p, 1e-4, 1 - 1e-4)
    w = df["clicks"].values
    rmse = float(np.sqrt(np.sum(w * (df["cvr"].values - p) ** 2) / w.sum()))
    ll = float(-np.sum(df["turns"] * np.log(p) + (df["clicks"] - df["turns"]) * np.log(1 - p)) / w.sum())
    t = df.assign(p=p)
    multi = t.groupby("ad_id").filter(lambda g: len(g) >= 3)
    top1 = None
    if len(multi):
        hit = multi.groupby("ad_id").apply(lambda g: g["mda"].iloc[g["p"].argmax()] == g["mda"].iloc[g["cvr"].argmax()],
                                           include_groups=False)
        top1 = float(hit.mean())
    return {"n_ads": int(df["ad_id"].nunique()), "n_cells": len(df), "rmse": rmse, "logloss": ll, "top1": top1}


@dataclass
class Uncertainty:
    sd_shared: dict = field(default_factory=dict)   # {"supported": σ, "unsupported": σ}
    sd_media: float = 0.3

    def total_sd(self, supported: np.ndarray, clicks: np.ndarray | None = None, p: np.ndarray | None = None):
        shared = np.where(supported, self.sd_shared["supported"], self.sd_shared["unsupported"])
        var = shared ** 2 + self.sd_media ** 2
        if clicks is not None:
            var = var + 1 / (np.maximum(clicks, 1) * p * (1 - p))
        return np.sqrt(var)


def fit_uncertainty(df: pd.DataFrame, pred_logit: np.ndarray, supported: np.ndarray) -> Uncertainty:
    """교차 검증 잔차 → 광고 공통 σ(근거 유무별), 매체별 σ. 클릭 수가 적어서 생기는 흔들림은 빼고 추정한다."""
    p = sigmoid(pred_logit)
    e = emp_logit(df["turns"].values, df["clicks"].values) - pred_logit
    vb = 1 / (np.maximum(df["clicks"].values, 1) * p * (1 - p))
    w = df["clicks"].values.astype(float)
    t = pd.DataFrame({"ad": df["ad_id"].values, "e": e, "w": w, "vb": vb, "sup": supported})
    shared = (t.e * t.w).groupby(t.ad).sum() / t.w.groupby(t.ad).sum()
    media = t.e - t.ad.map(shared)
    sd_media = float(np.sqrt(max(np.average(media ** 2, weights=w) - np.average(vb, weights=w), 0.01)))
    ad_sup = t.groupby("ad")["sup"].first()
    ad_vb = (t.vb * t.w).groupby(t.ad).sum() / t.w.groupby(t.ad).sum() / t.groupby("ad").size()
    sd_shared = {}
    for name, flag in (("supported", True), ("unsupported", False)):
        mask = ad_sup == flag
        if mask.sum() < 5:
            mask = ad_sup == ad_sup                                   # 표본이 적으면 전체로
        sd_shared[name] = float(np.sqrt(max(float(np.mean(shared[mask] ** 2) - np.mean(ad_vb[mask])), 0.01)))
    return Uncertainty(sd_shared=sd_shared, sd_media=sd_media)


def coverage(df: pd.DataFrame, pred_logit: np.ndarray, supported: np.ndarray, unc: Uncertainty) -> float:
    p = sigmoid(pred_logit)
    sd = unc.total_sd(supported, df["clicks"].values, p)
    lo, hi = sigmoid(pred_logit - Z80 * sd), sigmoid(pred_logit + Z80 * sd)
    actual = df["cvr"].values
    return float(np.mean((actual >= lo) & (actual <= hi)))


# ── 학습 · 평가 전체 ──

@dataclass
class Predictor:
    """서비스에 쓰는 학습 결과."""
    method: str
    glm: GLM
    pool: NeighborPool
    unc: Uncertainty
    cpc: dict                                       # {(shape, mda): 클릭당 비용}, {mda: …} 대체
    cpc_mda: dict
    overall_cvr: float
    catboost: object = None

    def predict_logit(self, df: pd.DataFrame, nb: dict) -> np.ndarray:
        base = self.glm.logit(df)
        if self.method == "glm":
            return base
        if self.method == "catboost":
            p = self.catboost.predict(_cb_frame(df, base, nb))
            return np.log(np.clip(p, 1e-4, 1 - 1e-4) / (1 - np.clip(p, 1e-4, 1 - 1e-4)))
        return base + nb["resid"]

    def cpc_for(self, shape: str, mda: str) -> float:
        return self.cpc.get((shape, mda), self.cpc_mda.get(mda, float(np.median(list(self.cpc_mda.values())))))


def _cb_frame(df: pd.DataFrame, base: np.ndarray, nb: dict) -> pd.DataFrame:
    x = df[CAT].astype(str).reset_index(drop=True).copy()
    x["glm_logit"], x["nb_resid"], x["nb_wsum"], x["max_sim"] = base, nb["resid"], nb["wsum"], nb["max_sim"]
    return x


def _fit_catboost(x: pd.DataFrame, y: np.ndarray, w: np.ndarray, seed: int = 42):
    from catboost import CatBoostRegressor
    m = CatBoostRegressor(iterations=400, depth=6, learning_rate=0.08, loss_function="RMSE", one_hot_max_size=80,
                          random_seed=seed, verbose=False, allow_writing_files=False)
    m.fit(x, y, sample_weight=w, cat_features=list(range(len(CAT))))
    return m


def _expand_nb(nb: dict, ad_ids: np.ndarray, uniq: np.ndarray) -> dict:
    idx = pd.Index(uniq).get_indexer(ad_ids)
    return {k: nb[k][idx] for k in ("resid", "wsum", "max_sim")}


def train_and_evaluate(past: pd.DataFrame, new: pd.DataFrame, emb: dict, log=print, folds: int = 5) -> dict:
    """past · new: cells() 결과. emb: {광고 key: 정규화된 임베딩}.

    1) 과거 광고만으로 교차 검증해 회귀 예측과 광고 잔차를 만들고, 이웃 가중치 설정(τ, λ)을 고른다.
    2) 과거 전체로 다시 학습해 신규 광고를 예측하고 방법별로 평가한다.
    3) 판단 기준대로 서비스 방법을 고르고, 그 방법의 불확실성을 과거 교차 검증 잔차로 추정한다.
    """
    past = past.reset_index(drop=True)
    new = new.reset_index(drop=True)
    past_ads = np.array(sorted(past["ad_id"].unique()))
    past_emb = np.vstack([emb[a] for a in past_ads])

    # 1) 과거 교차 검증
    oof = np.zeros(len(past))
    for tr, va in GroupKFold(n_splits=folds).split(past, groups=past["ad_id"]):
        oof[va] = GLM().fit(past.iloc[tr]).logit(past.iloc[va])
    resid = ad_residuals(past, oof).reindex(past_ads).values
    best = None
    for tau in TAUS:
        for lam in LAMBDAS:
            pool = NeighborPool(past_ads, past_emb, resid, tau, lam)
            nb = _expand_nb(pool.estimate(past_emb, past_ads), past["ad_id"].values, past_ads)
            ll = metrics(past, sigmoid(oof + nb["resid"]))["logloss"]
            if best is None or ll < best[0]:
                best = (ll, tau, lam)
    _, tau, lam = best
    pool = NeighborPool(past_ads, past_emb, resid, tau, lam)
    nb_past = _expand_nb(pool.estimate(past_emb, past_ads), past["ad_id"].values, past_ads)
    log(f"이웃 설정: τ={tau}, λ={lam}")

    # 2) 신규 광고 예측
    glm = GLM().fit(past)
    new_ads = np.array(sorted(new["ad_id"].unique()))
    new_emb = np.vstack([emb[a] for a in new_ads])
    nb_new = _expand_nb(pool.estimate(new_emb), new["ad_id"].values, new_ads)
    base_new = glm.logit(new)
    cb = _fit_catboost(_cb_frame(past, oof, nb_past), past["cvr"].values, past["clicks"].values.astype(float))
    preds = {
        "mean": np.full(len(new), past["turns"].sum() / past["clicks"].sum()),
        "table": table_predict(past, new),
        "glm": sigmoid(base_new),
        "glm_nb": sigmoid(base_new + nb_new["resid"]),
        "catboost": np.clip(cb.predict(_cb_frame(new, base_new, nb_new)), 1e-4, 1 - 1e-4),
    }
    subsets = {"all": np.ones(len(new), bool), "seen": new["item_seen"].values.astype(bool),
               "unseen": ~new["item_seen"].values.astype(bool)}
    evals = []
    for method, p in preds.items():
        for name, mask in subsets.items():
            if mask.sum():
                evals.append({"method": method, "subset": name, **metrics(new[mask], p[mask])})

    # 3) 서비스 방법 선택: RMSE가 가장 낮은 방법보다 2% 넘게 나쁘지 않은 것 중 가장 단순한 것
    rmse_all = {e["method"]: e["rmse"] for e in evals if e["subset"] == "all"}
    best_rmse = min(rmse_all.values())
    chosen = min((m for m, r in rmse_all.items() if r <= best_rmse * 1.02), key=SIMPLICITY.get)
    if chosen in ("mean", "table"):
        chosen = "glm"                                  # 범위 · 매체 비교에는 회귀가 필요하다 (기록에 남긴다)
    oof_chosen = {"glm": oof, "glm_nb": oof + nb_past["resid"],
                  "catboost": _oof_catboost(past, oof, nb_past, folds)}[chosen]
    sup_past = nb_past["max_sim"] >= SUPPORT_SIM
    unc = fit_uncertainty(past, oof_chosen, sup_past)
    logit_new = np.log(preds[chosen] / (1 - preds[chosen]))
    sup_new = nb_new["max_sim"] >= SUPPORT_SIM
    cov = {name: coverage(new[mask], logit_new[mask], sup_new[mask], unc) for name, mask in subsets.items() if mask.sum()}
    for e in evals:
        if e["method"] == chosen:
            e["coverage"] = cov.get(e["subset"])

    cost = past.groupby(["shape", "mda"])[["adv_cost", "clicks"]].sum()
    cost_m = past.groupby("mda")[["adv_cost", "clicks"]].sum()
    predictor = Predictor(
        method=chosen, glm=glm, pool=pool, unc=unc,
        cpc={k: float(v) for k, v in (cost["adv_cost"] / cost["clicks"]).items()},
        cpc_mda={k: float(v) for k, v in (cost_m["adv_cost"] / cost_m["clicks"]).items()},
        overall_cvr=float(past["turns"].sum() / past["clicks"].sum()),
        catboost=cb if chosen == "catboost" else None,
    )
    return {"predictor": predictor, "evals": evals, "chosen": chosen, "tau": tau, "lam": lam,
            "new_logit": logit_new, "nb_new": nb_new, "rmse_all": rmse_all}


def _oof_catboost(past: pd.DataFrame, oof: np.ndarray, nb_past: dict, folds: int) -> np.ndarray:
    out = np.zeros(len(past))
    x = _cb_frame(past, oof, nb_past)
    for tr, va in GroupKFold(n_splits=folds).split(past, groups=past["ad_id"]):
        m = _fit_catboost(x.iloc[tr], past["cvr"].values[tr], past["clicks"].values[tr].astype(float))
        out[va] = m.predict(x.iloc[va])
    out = np.clip(out, 1e-4, 1 - 1e-4)
    return np.log(out / (1 - out))
