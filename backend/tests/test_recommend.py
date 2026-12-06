import pytest

from ads.models import Ad
from ads.recommend import recommend

pytestmark = pytest.mark.django_db
AD = {"name": "블록 퍼즐 게임 신작", "industry": "게임", "shape": "퀴즈형", "os_type": "ANDROID",
      "start_quarter": "4Q", "rejoin_type": "NONE", "start_time": "EVENING"}


def test_twelve_media_ranked_with_ranges_and_budget():
    res = recommend(AD, goal="cvr", budget=1_000_000)
    cvrs = [m["cvr"] for m in res["media"]]
    assert len(cvrs) == 12 and cvrs == sorted(cvrs, reverse=True)
    assert all(m["cvr_lo"] <= m["cvr"] <= m["cvr_hi"] for m in res["media"])
    assert sum(m["p_best"] for m in res["media"]) == pytest.approx(1, abs=0.01)
    assert sum(m["share"] for m in res["allocation"]) == pytest.approx(100, abs=0.5)
    assert sum(m["budget"] for m in res["allocation"]) == pytest.approx(1_000_000, abs=5000)


def test_eff_goal_ranks_by_conversions_per_won():
    effs = [m["eff"] for m in recommend(AD, goal="eff")["media"]]
    assert effs == sorted(effs, reverse=True)


def test_rerun_of_past_ad_uses_its_history_as_evidence():
    past = Ad.objects.filter(period="past").first()
    res = recommend({**AD, "name": past.name, "industry": past.industry, "shape": past.shape})
    assert res["neighbors"]["max_sim"] > 0.99
    assert res["neighbors"]["items"][0]["name"] == past.name
