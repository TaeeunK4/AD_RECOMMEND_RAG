"""학습 실행: 가설 검정 → 과거 / 신규 나누기 → 신규 광고 예측 평가 · 서비스 방법 선택 → 예산 배분 시뮬레이션 → 분석 문서.

결과는 한 트랜잭션으로 바꿔 넣는다. 중간에 실패하면 이전 결과가 그대로 남는다.
"""

from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from django.db import transaction

from ads.models import (INDUSTRY_OTHER, LABEL_VARIABLES, TARGETS, Ad, HypothesisTest, MethodEval, PipelineRun,
                        PolicyEval, Report, ReportDoc)
from ads.pipeline import predictor as pr
from ads.pipeline import reports, simulate, stats
from rag.embedder import get_embedder
from rag.text import clean_name

NEW_SHARE = 0.2
PREDICTOR_FILE = "predictor.joblib"


def load_frame() -> pd.DataFrame:
    """가설 검정용: 성과 행 + 광고 속성. 산업군을 알 수 없는 광고(기타)는 뺀다."""
    rows = Report.objects.exclude(ad__industry=INDUSTRY_OTHER).values(
        "mda", "cvr", "eff", "ats", "ad__industry", "ad__os_type", "ad__start_quarter", "ad__rejoin_type",
        "ad__limit_type", "ad__shape", "ad__start_time")
    df = pd.DataFrame(rows)
    df.columns = [c.removeprefix("ad__") for c in df.columns]
    return df


def split_periods(ads: pd.DataFrame) -> pd.DataFrame:
    """시작일 순 앞 80%는 과거, 뒤 20%는 신규. 신규 광고는 상품이 과거에 있었는지 표시한다."""
    ads = ads.sort_values(["start_date", "key"]).reset_index(drop=True)
    cut = int(len(ads) * (1 - NEW_SHARE))
    ads["period"] = np.where(ads.index < cut, "past", "new")
    seen = set(ads.loc[ads["period"] == "past", "item"])
    ads["item_seen"] = (ads["period"] == "new") & ads["item"].isin(seen)
    return ads


def embed_names(ads: pd.DataFrame) -> dict:
    vecs = np.asarray(get_embedder().queries([clean_name(n) for n in ads["name"]]), dtype=float)
    vecs /= np.linalg.norm(vecs, axis=1, keepdims=True)
    return dict(zip(ads["key"], vecs))


def predictor_path(model_dir: Path) -> Path:
    return Path(model_dir) / PREDICTOR_FILE


def run(model_dir: Path, log=print, seeds: int = 5) -> PipelineRun:
    df = load_frame()
    ivs = list(LABEL_VARIABLES)
    tests = stats.run_all(df, ivs, TARGETS)
    kept = stats.kept_variables(tests, ivs)
    log(f"가설 검정에서 의미 있는 변수: {kept}")

    ads = split_periods(pd.DataFrame(Ad.objects.values()))
    rep = pd.DataFrame(Report.objects.values("ad_id", "mda", "clicks", "turns", "adv_cost"))
    allc = pr.cells(rep, ads)
    past, new = allc[allc["period"] == "past"], allc[allc["period"] == "new"]
    n_new = ads[ads["period"] == "new"]
    log(f"과거 광고 {int((ads['period'] == 'past').sum())}건, 신규 {len(n_new)}건 "
        f"(재집행 {int(n_new['item_seen'].sum())} · 신상품 {int((~n_new['item_seen']).sum())})")

    emb = embed_names(ads)
    result = pr.train_and_evaluate(past, new, emb, log=log)
    for e in result["evals"]:
        if e["subset"] == "all":
            log(f"  {e['method']:9} RMSE {e['rmse']:.4f} · 로그 손실 {e['logloss']:.4f} · 1순위 {e['top1'] or 0:.3f}")
    log(f"서비스 방법: {result['chosen']}")
    predictor = result["predictor"]

    new_ads = ads[ads["period"] == "new"].reset_index(drop=True)
    nb_ads = predictor.pool.estimate(np.vstack([emb[k] for k in new_ads["key"]]))
    policies = simulate.simulate(new_ads, predictor, nb_ads, seeds=seeds, log=log)

    summary = {
        "n_past": int((ads["period"] == "past").sum()), "n_new": len(new_ads),
        "n_seen": int(new_ads["item_seen"].sum()), "n_unseen": int((~new_ads["item_seen"]).sum()),
        "tau": result["tau"], "lam": result["lam"],
        "sd_shared": predictor.unc.sd_shared, "sd_media": predictor.unc.sd_media,
        "rmse_all": result["rmse_all"], "best_policy": max(policies, key=lambda p: p["ratio"])["policy"],
        "budget": {"daily": simulate.DAILY_BUDGET, "days": simulate.DAYS},
    }
    docs = ([reports.overview(df, len(ads), summary), reports.method_doc(summary)]
            + reports.test_docs(tests, kept) + reports.eval_docs(result["evals"], result["chosen"], summary)
            + [reports.policy_doc(policies, summary)])

    model_dir = Path(model_dir)
    model_dir.mkdir(parents=True, exist_ok=True)
    joblib.dump(predictor, predictor_path(model_dir))
    with transaction.atomic():
        for model in (HypothesisTest, MethodEval, PolicyEval):
            model.objects.all().delete()
        ReportDoc.objects.exclude(kind="classifier").delete()
        for row in ads[["key", "period", "item_seen"]].itertuples():
            Ad.objects.filter(key=row.key).update(period=row.period, item_seen=bool(row.item_seen))
        HypothesisTest.objects.bulk_create(HypothesisTest(
            iv=r.iv, dv=r.dv, method=r.method, p_value=r.p_value, effect_size_type=r.effect_size_type,
            effect_size=r.effect_size, rejected=r.rejected, effect_label=r.effect_label) for r in tests)
        MethodEval.objects.bulk_create(MethodEval(**e) for e in result["evals"])
        PolicyEval.objects.bulk_create(PolicyEval(**p) for p in policies)
        ReportDoc.objects.bulk_create(ReportDoc(**d) for d in docs)
        return PipelineRun.objects.create(kept_variables=kept, chosen_method=result["chosen"], n_rows=len(df),
                                          summary=summary)
