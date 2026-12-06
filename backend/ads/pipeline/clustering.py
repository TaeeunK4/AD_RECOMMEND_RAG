"""조합 라벨과 GMM 군집.

검정을 통과한 변수의 값 조합마다 라벨을 붙이고, 라벨별 평균 성과로 GMM 군집을 만든다.
군집 수는 2~6개 중 BIC가 가장 작은 값으로 정한다.
"""

import itertools

import numpy as np
import pandas as pd
from sklearn.mixture import GaussianMixture
from sklearn.preprocessing import StandardScaler

from ads.models import LABEL_VARIABLES, TARGETS

N_RANGE = range(2, 7)               # 해석할 수 있는 군집 수
MIN_ROWS = 30                    # 라벨 평균을 믿을 수 있는 최소 행 수


def master_map(kept: list[str]) -> pd.DataFrame:
    combos = list(itertools.product(*[LABEL_VARIABLES[v] for v in kept]))
    out = pd.DataFrame(combos, columns=kept)
    out["label"] = range(len(out))
    return out


def label_means(df: pd.DataFrame, kept: list[str]) -> pd.DataFrame:
    g = df.groupby(kept)
    means = g[TARGETS].mean()
    means["n_rows"] = g.size()
    return means.reset_index()


def fit_gmm(means: pd.DataFrame, seed: int = 42) -> tuple[np.ndarray, int, dict[int, float]]:
    """(라벨별 군집, 군집 수, 군집 수별 BIC)"""
    x = StandardScaler().fit_transform(np.log1p(means[TARGETS].to_numpy()))   # EFF는 치우쳐 있어 로그
    bic = {}
    for n in N_RANGE:
        if n >= len(means):
            break
        bic[n] = GaussianMixture(n_components=n, random_state=seed, n_init=3).fit(x).bic(x)
    best = min(bic, key=bic.get)
    model = GaussianMixture(n_components=best, random_state=seed, n_init=3).fit(x)
    return model.predict(x), best, bic


def assign_clusters(df: pd.DataFrame, kept: list[str]) -> tuple[pd.DataFrame, pd.DataFrame, dict]:
    """(전체 라벨 표, 군집이 붙은 행, 정보)"""
    labels = master_map(kept)
    means = label_means(df, kept)
    reliable = means[means["n_rows"] >= MIN_ROWS].reset_index(drop=True)
    clusters, n, bic = fit_gmm(reliable)
    reliable["cluster"] = clusters
    # 군집 번호를 평균 CVR 오름차순으로 다시 매겨 실행마다 같은 의미가 되게 한다
    order = reliable.groupby("cluster")["cvr"].mean().sort_values().index
    remap = {old: new for new, old in enumerate(order)}
    reliable["cluster"] = reliable["cluster"].map(remap)

    labels = labels.merge(means, on=kept, how="left").merge(reliable[kept + ["cluster"]], on=kept, how="left")
    rows = df.merge(reliable[kept + ["cluster"]], on=kept, how="inner")
    info = {"n_clusters": n, "bic": {str(k): round(v, 1) for k, v in bic.items()},
            "n_labels": len(labels), "n_reliable_labels": len(reliable), "min_rows": MIN_ROWS}
    return labels, rows, info
