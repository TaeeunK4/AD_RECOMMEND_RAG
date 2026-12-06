"""새 광고 → 매체 12개 전환율 예측과 80% 범위, 각 매체가 최선일 확률, 첫날 예산 배분, 근거가 된 비슷한 과거 광고."""

from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from django.conf import settings
from django.db.models import Sum

from ads.models import GOALS, Ad, Report
from ads.pipeline.predictor import SUPPORT_SIM, Z80, sigmoid
from ads.pipeline.run import predictor_path
from ads.synth import MEDIA
from rag.embedder import get_embedder
from rag.text import clean_name

SAMPLES = 4000
MIN_SHARE = 0.05          # 최선일 확률이 이보다 낮은 매체는 첫날 예산에서 뺀다
N_EVIDENCE = 5
_cache: dict = {}


class NotReady(Exception):
    pass


def load_predictor():
    path = predictor_path(Path(settings.MODEL_DIR))
    if not path.exists():
        raise NotReady("학습 결과가 없습니다")
    mtime = path.stat().st_mtime
    if _cache.get("mtime") != mtime:
        _cache.update(mtime=mtime, predictor=joblib.load(path))
    return _cache["predictor"]


def _evidence(pred, nb: dict, base_top: float) -> list[dict]:
    keys = [int(pred.pool.ids[i]) for i in nb["top"][0][:N_EVIDENCE]]
    names = dict(Ad.objects.filter(key__in=keys).values_list("key", "name"))
    stats = {r["ad_id"]: r for r in Report.objects.filter(ad_id__in=keys).values("ad_id")
             .annotate(c=Sum("clicks"), t=Sum("turns"))}
    w = nb["weights"][0][:N_EVIDENCE]
    out = []
    for i, key in enumerate(keys):
        r = float(pred.pool.resid[nb["top"][0][i]])
        st = stats.get(key, {"c": 0, "t": 0})
        out.append({"name": names.get(key, ""), "similarity": round(float(nb["sims"][0][i]), 3),
                    "weight": round(float(w[i] / (nb["wsum"][0] + pred.pool.lam)), 3),
                    "cvr": round(st["t"] / st["c"], 4) if st["c"] else None,
                    "lift_pp": round(float(sigmoid(base_top + r) - sigmoid(base_top)) * 100, 1) + 0.0})
    return out


def recommend(ad: dict, goal: str = "cvr", budget: int | None = None, seed: int = 0) -> dict:
    """ad: name, industry, shape, os_type, start_quarter, rejoin_type, start_time"""
    pred = load_predictor()
    q = np.asarray(get_embedder().queries([clean_name(ad["name"])]), dtype=float)
    q /= np.linalg.norm(q, axis=1, keepdims=True)
    nb = pred.pool.estimate(q)
    rows = pd.DataFrame([{**ad, "mda": m, "mda_shape": f"{m}|{ad['shape']}"} for m in MEDIA])
    nb_rows = {k: np.repeat(nb[k], len(MEDIA)) for k in ("resid", "wsum", "max_sim")}
    logit = pred.predict_logit(rows, nb_rows)
    base = pred.glm.logit(rows)
    supported = bool(nb["max_sim"][0] >= SUPPORT_SIM)
    sd_shared = pred.unc.sd_shared["supported" if supported else "unsupported"]
    sd = float(np.sqrt(sd_shared ** 2 + pred.unc.sd_media ** 2))
    cpc = np.array([pred.cpc_for(ad["shape"], m) for m in MEDIA])
    scale = 1000 / cpc if goal == "eff" else np.ones(len(MEDIA))

    rng = np.random.default_rng(seed)
    draws = sigmoid(logit[None, :] + rng.normal(0, sd_shared, (SAMPLES, 1))
                    + rng.normal(0, pred.unc.sd_media, (SAMPLES, len(MEDIA)))) * scale
    p_best = np.bincount(draws.argmax(1), minlength=len(MEDIA)) / SAMPLES
    share = np.where(p_best >= MIN_SHARE, p_best, 0)
    share = share / share.sum() if share.sum() else np.full(len(MEDIA), 1 / len(MEDIA))

    p = sigmoid(logit)
    lo, hi = sigmoid(logit - Z80 * sd), sigmoid(logit + Z80 * sd)
    media = [{"mda": m, "cvr": round(float(p[i]), 4), "cvr_lo": round(float(lo[i]), 4), "cvr_hi": round(float(hi[i]), 4),
              "cpc": round(float(cpc[i]), 1), "eff": round(float(p[i] * 1000 / cpc[i]), 2),
              "eff_lo": round(float(lo[i] * 1000 / cpc[i]), 2), "eff_hi": round(float(hi[i] * 1000 / cpc[i]), 2),
              "p_best": round(float(p_best[i]), 3), "share": round(float(share[i]) * 100, 1),
              "budget": int(round(share[i] * budget, -3)) if budget else None,
              "base_cvr": round(float(sigmoid(base[i])), 4)}
             for i, m in enumerate(MEDIA)]
    media.sort(key=lambda r: -r[goal])
    for rank, r in enumerate(media, 1):
        r["rank"] = rank
    top = next(i for i, m in enumerate(MEDIA) if m == media[0]["mda"])
    return {
        "goal": goal, "goal_label": GOALS[goal], "method": pred.method, "ad": ad,
        "neighbors": {"supported": supported, "max_sim": round(float(nb["max_sim"][0]), 3),
                      "lift_pp": round(float(p[top] - sigmoid(base[top])) * 100, 1) + 0.0,
                      "items": _evidence(pred, nb, float(base[top])) if pred.method != "glm" else []},
        "interval": "80%", "media": media,
        "allocation": [r for r in media if r["share"] > 0],
    }
