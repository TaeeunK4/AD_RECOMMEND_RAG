import pytest

from ads.models import Ad, HypothesisTest, MethodEval, PipelineRun, PolicyEval, ReportDoc
from ads.pipeline.predictor import METHODS, SIMPLICITY

pytestmark = pytest.mark.django_db


def test_periods_split_by_start_date_and_mark_reruns():
    past = Ad.objects.filter(period="past")
    new = Ad.objects.filter(period="new")
    assert new.count() == pytest.approx(Ad.objects.count() * 0.2, abs=1)
    assert max(past.values_list("start_date", flat=True)) <= min(new.values_list("start_date", flat=True))
    past_items = set(past.values_list("item", flat=True))
    for ad in new:
        assert ad.item_seen == (ad.item in past_items)


def test_every_method_evaluated_on_new_ads():
    methods = set(MethodEval.objects.filter(subset="all").values_list("method", flat=True))
    assert methods == set(METHODS)
    assert HypothesisTest.objects.count() == 5 * 3


def test_chosen_method_follows_rule():
    run = PipelineRun.objects.latest("id")
    rmse = dict(MethodEval.objects.filter(subset="all").values_list("method", "rmse"))
    within = [m for m, r in rmse.items() if r <= min(rmse.values()) * 1.02]
    expected = min(within, key=SIMPLICITY.get)
    expected = "glm" if expected in ("mean", "table") else expected
    assert run.chosen_method == expected
    assert MethodEval.objects.get(method=run.chosen_method, subset="all").coverage is not None


def test_simulation_policies_compared_to_oracle():
    ratio = dict(PolicyEval.objects.values_list("policy", "ratio"))
    assert set(ratio) == {"uniform", "fixed", "explore", "thompson"}
    assert all(0 < r < 1.2 for r in ratio.values())
    assert ratio["thompson"] > ratio["uniform"]


def test_report_docs_cover_each_topic():
    kinds = set(ReportDoc.objects.values_list("kind", flat=True))
    assert {"data", "method", "test", "eval", "policy", "classifier"} <= kinds
