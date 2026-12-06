"""학습 실행: 검정 → 조합 라벨 → 군집 → 군집별 모델 → 조건별 예측 → 분석 문서.

결과는 한 트랜잭션으로 바꿔 넣는다. 중간에 실패하면 이전 결과가 그대로 남는다.
"""

from pathlib import Path

import pandas as pd
from django.db import transaction

from ads.models import (INDUSTRY_OTHER, LABEL_VARIABLES, TARGETS, Ad, ClusterModel, ClusterProfile, HypothesisTest,
                        MasterLabel, PipelineRun, Prediction, Report, ReportDoc)
from ads.pipeline import clustering, modeling, reports, stats

LEVEL = [(1.1, "높음"), (0.9, "보통")]          # 전체 평균 대비 비율 → 낮음 / 보통 / 높음
METRIC_SHORT = {"cvr": "전환율", "eff": "비용 효율", "ats": "달성률"}


def load_frame() -> pd.DataFrame:
    """성과 행 + 광고 속성. 산업군을 알 수 없는 광고(기타)는 분석에서 뺀다."""
    rows = Report.objects.exclude(ad__industry=INDUSTRY_OTHER).values(
        "mda", "cvr", "eff", "ats", "ad__industry", "ad__os_type", "ad__start_quarter", "ad__rejoin_type",
        "ad__limit_type", "ad__shape", "ad__start_time")
    df = pd.DataFrame(rows)
    df.columns = [c.removeprefix("ad__") for c in df.columns]
    return df


def _level(value: float, overall: float) -> str:
    ratio = value / overall
    return next((label for cut, label in LEVEL if ratio >= cut), "낮음")


def profile(rows: pd.DataFrame, cluster: int, kept: list[str], overall: dict) -> dict:
    part = rows[rows["cluster"] == cluster]
    avg = {t: float(part[t].mean()) for t in TARGETS}
    return {
        "cluster": cluster,
        "n_labels": int(part.groupby(kept).ngroups),
        "n_rows": len(part),
        "avg_cvr": avg["cvr"], "avg_eff": avg["eff"], "avg_ats": avg["ats"],
        "summary": " · ".join(f"{METRIC_SHORT[t]} {_level(avg[t], overall[t])}" for t in TARGETS),
        "top_values": {v: part[v].value_counts().head(2).index.tolist() for v in kept},
    }


def run(model_dir: Path | None = None, log=print) -> PipelineRun:
    df = load_frame()
    ivs = list(LABEL_VARIABLES)
    results = stats.run_all(df, ivs, TARGETS)
    kept = stats.kept_variables(results, ivs)
    log(f"검정 통과 변수: {kept}")

    labels, rows, info = clustering.assign_clusters(df, kept)
    log(f"군집 {info['n_clusters']}개 (라벨 {info['n_reliable_labels']}/{info['n_labels']}개 사용)")
    overall = {t: float(df[t].mean()) for t in TARGETS}
    clusters = sorted(rows["cluster"].unique())
    profiles = [profile(rows, c, kept, overall) for c in clusters]

    models, preds = [], []
    for c in clusters:
        fitted = modeling.fit_cluster(rows, c, model_dir)
        models += [{"cluster": int(c), "target": r.target, "n_train": r.n_train, "rmse_val": r.rmse_val,
                    "rmse_baseline": r.rmse_baseline, "constant": r.constant} for r in fitted]
        preds.append(modeling.predict_conditions(rows, c, fitted))
        log(f"군집 {c}: " + ", ".join(f"{r.target} RMSE {r.rmse_val:.4f}/{r.rmse_baseline:.4f}" for r in fitted))
    preds = pd.concat(preds, ignore_index=True)

    docs = ([reports.overview(df, Ad.objects.count()), reports.labeling_doc(kept, info), reports.scoring_doc()]
            + reports.test_docs(results, kept) + reports.cluster_docs(profiles) + reports.model_docs(models, preds))

    with transaction.atomic():
        for model in (HypothesisTest, MasterLabel, ClusterProfile, ClusterModel, Prediction):
            model.objects.all().delete()
        ReportDoc.objects.exclude(kind="classifier").delete()
        HypothesisTest.objects.bulk_create(HypothesisTest(
            iv=r.iv, dv=r.dv, method=r.method, p_value=r.p_value, effect_size_type=r.effect_size_type,
            effect_size=r.effect_size, rejected=r.rejected, effect_label=r.effect_label) for r in results)
        MasterLabel.objects.bulk_create(MasterLabel(
            label=int(l["label"]), combo={v: l[v] for v in kept},
            cluster=None if pd.isna(l["cluster"]) else int(l["cluster"]),
            n_rows=0 if pd.isna(l["n_rows"]) else int(l["n_rows"]),
            avg_cvr=None if pd.isna(l["cvr"]) else float(l["cvr"]),
            avg_eff=None if pd.isna(l["eff"]) else float(l["eff"]),
            avg_ats=None if pd.isna(l["ats"]) else float(l["ats"])) for l in labels.to_dict("records"))
        ClusterProfile.objects.bulk_create(ClusterProfile(**{**p, "cluster": int(p["cluster"])}) for p in profiles)
        ClusterModel.objects.bulk_create(ClusterModel(**m) for m in models)
        Prediction.objects.bulk_create(Prediction(**{**p, "cluster": int(p["cluster"])})
                                       for p in preds.to_dict("records"))
        ReportDoc.objects.bulk_create(ReportDoc(**d) for d in docs)
        return PipelineRun.objects.create(kept_variables=kept, n_clusters=info["n_clusters"], n_rows=len(df),
                                          summary={**info, "overall": overall})
