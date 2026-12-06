"""API: 메타 정보, 추천, 산업군 분류, 분석 Q&A, 분석 결과."""

from rest_framework.decorators import api_view
from rest_framework.response import Response

from ads import recommend as rec
from ads.models import (FEATURES, INDUSTRIES, LIMIT_TYPES, OS_TYPES, QUARTERS, REJOIN_TYPES, ClassifierEval,
                        ClusterModel, ClusterProfile, HypothesisTest, MasterLabel, PipelineRun, ReportDoc)
from api.serializers import AskIn, ClassifyIn, RecommendIn
from rag import classifier, llm, qa, store


def _valid(serializer_cls, data) -> dict:
    s = serializer_cls(data=data)
    s.is_valid(raise_exception=True)
    return s.validated_data


@api_view(["GET"])
def meta(request):
    run = PipelineRun.objects.order_by("-id").first()
    return Response({
        "ready": run is not None and store.count(store.AD_NAMES) > 0,
        "llm_enabled": llm.enabled(),
        "options": {"industry": INDUSTRIES, "os_type": OS_TYPES, "start_quarter": QUARTERS,
                    "rejoin_type": REJOIN_TYPES, "limit_type": LIMIT_TYPES,
                    "goal": [{"value": k, "label": v} for k, v in rec.GOAL_LABEL.items()]},
        "kept_variables": run.kept_variables if run else [],
        "trained_at": run.created_at if run else None,
    })


@api_view(["POST"])
def recommend(request):
    data = _valid(RecommendIn, request.data)
    goal, budget = data.pop("goal"), data.pop("budget", None)
    return Response(rec.recommend(data, goal=goal, budget=budget))


@api_view(["POST"])
def classify(request):
    data = _valid(ClassifyIn, request.data)
    return Response(classifier.classify(data["name"], use_llm=data["use_llm"]))


@api_view(["POST"])
def ask(request):
    data = _valid(AskIn, request.data)
    return Response(qa.ask(data["question"], data["context"]))


@api_view(["GET"])
def insights(request):
    run = PipelineRun.objects.order_by("-id").first()
    if run is None:
        raise rec.NotReady()
    return Response({
        "run": {"kept_variables": run.kept_variables, "n_clusters": run.n_clusters, "n_rows": run.n_rows,
                "summary": run.summary, "trained_at": run.created_at},
        "features": FEATURES,
        "tests": list(HypothesisTest.objects.values()),
        "clusters": list(ClusterProfile.objects.order_by("cluster").values()),
        "models": list(ClusterModel.objects.order_by("cluster", "target").values()),
        "labels": {"total": MasterLabel.objects.count(),
                   "with_cluster": MasterLabel.objects.exclude(cluster=None).count()},
        "classifier": list(ClassifierEval.objects.values("method", "n", "accuracy", "macro_f1", "per_class",
                                                         "mistakes")),
        "docs": list(ReportDoc.objects.order_by("kind", "doc_id").values("doc_id", "kind", "title")),
    })
