"""가설 검정: 변수별로 성과 지표 평균이 집단 간에 다른지 확인한다.

분포가 크게 치우치면 Kruskal-Wallis, 등분산이 아니면 Welch ANOVA, 그 외에는 ANOVA.
행이 많으면 작은 차이도 유의해지므로 p 값과 효과 크기를 함께 본다.
"""

from dataclasses import dataclass

import numpy as np
import pandas as pd
from scipy import stats

ALPHA = 0.05
SKEW_LIMIT = 2.0
EFFECT_CUTS = [(0.01, "VERY SMALL"), (0.06, "SMALL"), (0.14, "MEDIUM")]   # 이상이면 LARGE (Cohen 기준)


@dataclass(frozen=True)
class TestResult:
    iv: str
    dv: str
    method: str
    p_value: float
    effect_size_type: str
    effect_size: float

    @property
    def rejected(self) -> bool:
        return self.p_value < ALPHA

    @property
    def effect_label(self) -> str:
        for cut, label in EFFECT_CUTS:
            if self.effect_size < cut:
                return label
        return "LARGE"

    @property
    def meaningful(self) -> bool:
        return self.rejected and self.effect_label != "VERY SMALL"


def welch_anova(groups: list[np.ndarray]) -> tuple[float, float]:
    """Welch의 이분산 ANOVA. (F, p)"""
    k = len(groups)
    n = np.array([len(g) for g in groups], dtype=float)
    means = np.array([g.mean() for g in groups])
    var = np.array([g.var(ddof=1) for g in groups])
    w = n / var
    grand = (w * means).sum() / w.sum()
    a = (w * (means - grand) ** 2).sum() / (k - 1)
    tmp = (((1 - w / w.sum()) ** 2) / (n - 1)).sum()
    b = 1 + 2 * (k - 2) / (k ** 2 - 1) * tmp
    f = a / b
    df2 = (k ** 2 - 1) / (3 * tmp)
    return float(f), float(stats.f.sf(f, k - 1, df2))


def choose_method(groups: list[np.ndarray]) -> str:
    if any(abs(stats.skew(g)) >= SKEW_LIMIT for g in groups):
        return "Kruskal-Wallis"
    if stats.levene(*groups).pvalue < ALPHA:
        return "Welch ANOVA"
    return "ANOVA"


def run_test(df: pd.DataFrame, iv: str, dv: str) -> TestResult:
    groups = [g[dv].to_numpy(dtype=float) for _, g in df.groupby(iv) if len(g) >= 3]
    k, n_total = len(groups), sum(len(g) for g in groups)
    method = choose_method(groups)
    if method == "Kruskal-Wallis":
        h, p = stats.kruskal(*groups)
        return TestResult(iv, dv, method, float(p), "epsilon_squared", float(max(0.0, h / (n_total - 1))))
    if method == "Welch ANOVA":
        f, p = welch_anova(groups)
        omega = (k - 1) * (f - 1) / ((k - 1) * (f - 1) + n_total)
        return TestResult(iv, dv, method, p, "omega_squared", float(max(0.0, omega)))
    f, p = stats.f_oneway(*groups)
    values = np.concatenate(groups)
    ss_between = sum(len(g) * (g.mean() - values.mean()) ** 2 for g in groups)
    ss_total = ((values - values.mean()) ** 2).sum()
    return TestResult(iv, dv, method, float(p), "eta_squared", float(ss_between / ss_total))


def run_all(df: pd.DataFrame, ivs: list[str], dvs: list[str]) -> list[TestResult]:
    return [run_test(df, iv, dv) for iv in ivs for dv in dvs]


def kept_variables(results: list[TestResult], ivs: list[str]) -> list[str]:
    """모든 지표에서 귀무가설을 기각하고 효과 크기가 VERY SMALL이 아닌 변수만 라벨에 쓴다."""
    return [iv for iv in ivs if all(r.meaningful for r in results if r.iv == iv)]
