"""군집별 성과 예측 모델 (CatBoost).

집행 조건(광고 형태 · 매체 · 시작 시간)으로 CVR · EFF · ATS를 예측한다.
평균값 예측(기준선)과 RMSE를 함께 남겨 모델이 실제로 나은지 확인한다.
조건 값의 종류가 적어(최대 12개) 원-핫 인코딩을 쓴다. 기본 방식과 정확도는 같고 학습이 100배 이상 빠르다.
"""

from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd
from catboost import CatBoostRegressor
from sklearn.model_selection import train_test_split

from ads.models import FEATURES, TARGETS

DEPTHS = (4, 6)


@dataclass
class TargetResult:
    cluster: int
    target: str
    n_train: int
    rmse_val: float
    rmse_baseline: float
    constant: bool
    model: CatBoostRegressor | None
    value: float | None = None          # 상수 대체값


def rmse(a: np.ndarray, b: np.ndarray) -> float:
    return float(np.sqrt(np.mean((a - b) ** 2)))


def fit_target(df: pd.DataFrame, cluster: int, target: str, seed: int = 42) -> TargetResult:
    x, y = df[FEATURES].astype(str), df[target].to_numpy(dtype=float)
    if np.unique(y).size == 1:
        return TargetResult(cluster, target, len(y), 0.0, 0.0, True, None, float(y[0]))
    x_tr, x_va, y_tr, y_va = train_test_split(x, y, test_size=0.2, random_state=seed)
    best = None
    for depth in DEPTHS:
        m = CatBoostRegressor(iterations=400, depth=depth, learning_rate=0.08, loss_function="RMSE",
                              one_hot_max_size=16, random_seed=seed, verbose=False, allow_writing_files=False)
        m.fit(x_tr, y_tr, cat_features=list(range(len(FEATURES))), eval_set=(x_va, y_va),
              early_stopping_rounds=60)
        score = rmse(y_va, m.predict(x_va))
        if best is None or score < best[0]:
            best = (score, m)
    baseline = rmse(y_va, np.full_like(y_va, y_tr.mean()))
    return TargetResult(cluster, target, len(y_tr), best[0], baseline, False, best[1])


def fit_cluster(df: pd.DataFrame, cluster: int, model_dir: Path | None = None) -> list[TargetResult]:
    part = df[df["cluster"] == cluster]
    results = [fit_target(part, cluster, t) for t in TARGETS]
    if model_dir:
        model_dir.mkdir(parents=True, exist_ok=True)
        for r in results:
            if r.model is not None:
                r.model.save_model(str(model_dir / f"cluster{cluster}_{r.target}.cbm"))
    return results


def predict_conditions(df: pd.DataFrame, cluster: int, results: list[TargetResult]) -> pd.DataFrame:
    """군집 데이터에 실제로 있었던 조건 조합 전부에 대한 예측."""
    cond = df.loc[df["cluster"] == cluster, FEATURES].astype(str).drop_duplicates().reset_index(drop=True)
    out = cond.copy()
    for r in results:
        out[f"pred_{r.target}"] = r.value if r.constant else r.model.predict(cond)
    out["cluster"] = cluster
    return out
