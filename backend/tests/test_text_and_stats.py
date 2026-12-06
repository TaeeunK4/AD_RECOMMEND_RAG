import numpy as np
import pandas as pd
import pytest

from ads.pipeline import stats
from rag.text import clean_name


def test_clean_name_strips_noise():
    assert clean_name("[정답입력] 첨단 파스타 맛집(3)") == "첨단 파스타 맛집"
    assert clean_name("삼성 판매자더보기 클릭 2080 맞추기 12.2") == "삼성 2080"
    assert clean_name("[정답입력]") == "[정답입력]"           # 다 지워지면 원문 유지


def test_method_choice():
    rng = np.random.default_rng(0)
    same = [rng.normal(0, 1, 300) for _ in range(3)]
    assert stats.choose_method(same) == "ANOVA"
    unequal = [rng.normal(0, s, 300) for s in (1, 3, 6)]
    assert stats.choose_method(unequal) == "Welch ANOVA"
    skewed = [rng.exponential(1, 300) ** 3 for _ in range(3)]
    assert stats.choose_method(skewed) == "Kruskal-Wallis"


def test_effect_size_separates_strong_and_tiny_effects():
    rng = np.random.default_rng(1)
    df = pd.DataFrame({"g": np.repeat(["a", "b", "c"], 2000)})
    df["strong"] = rng.normal(0, 1, len(df)) + df["g"].map({"a": 0, "b": 1, "c": 2})
    df["tiny"] = rng.normal(0, 1, len(df)) + df["g"].map({"a": 0, "b": 0.02, "c": 0.04})
    strong, tiny = stats.run_test(df, "g", "strong"), stats.run_test(df, "g", "tiny")
    assert strong.meaningful and strong.effect_label == "LARGE"
    assert not tiny.meaningful


def test_welch_matches_statsmodels():
    from statsmodels.stats.oneway import anova_oneway
    rng = np.random.default_rng(2)
    groups = [rng.normal(m, s, n) for m, s, n in ((0, 1, 40), (0.5, 3, 25), (1, 0.5, 60))]
    f, p = stats.welch_anova(groups)
    ref = anova_oneway(groups, use_var="unequal")
    assert f == pytest.approx(ref.statistic) and p == pytest.approx(ref.pvalue)
