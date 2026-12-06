import pytest

from ads.models import (ClusterModel, ClusterProfile, HypothesisTest, MasterLabel, PipelineRun, Prediction,
                        ReportDoc)

pytestmark = pytest.mark.django_db


def test_tests_keep_strong_variables_and_drop_weak():
    run = PipelineRun.objects.latest("id")
    assert "industry" in run.kept_variables
    assert "rejoin_type" not in run.kept_variables          # 아주 작은 효과
    assert "limit_type" not in run.kept_variables           # 달성률에만 영향
    assert HypothesisTest.objects.count() == 5 * 3


def test_clusters_models_and_predictions_exist():
    run = PipelineRun.objects.latest("id")
    assert ClusterProfile.objects.count() == run.n_clusters >= 2
    assert ClusterModel.objects.count() == run.n_clusters * 3
    assert Prediction.objects.values("cluster").distinct().count() == run.n_clusters
    assert MasterLabel.objects.exclude(cluster=None).exists()


def test_report_docs_cover_each_topic():
    kinds = set(ReportDoc.objects.values_list("kind", flat=True))
    assert {"data", "test", "cluster", "model", "scoring", "classifier"} <= kinds
    assert ReportDoc.objects.filter(doc_id="test-rejoin_type", body__contains="제외").exists()
