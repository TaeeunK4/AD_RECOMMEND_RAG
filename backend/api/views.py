"""API: 메타 정보, 추천, 자연어 추천, 산업군 분류, 분석 Q&A, 검증 결과."""

from pathlib import Path

from django.conf import settings
from rest_framework.decorators import api_view
from rest_framework.response import Response

from ads import agent
from ads import recommend as rec
from ads.models import (GOALS, INDUSTRIES, OS_TYPES, QUARTERS, REJOIN_TYPES, SHAPES, START_TIMES, ClassifierEval,
                        HypothesisTest, MethodEval, PipelineRun, PolicyEval, ReportDoc)
from ads.pipeline.run import predictor_path
from api.serializers import AskIn, ClassifyIn, PlanIn, RecommendIn
from rag import classifier, llm, qa, store


def _valid(serializer_cls, data) -> dict:
    s = serializer_cls(data=data)
    s.is_valid(raise_exception=True)
    return s.validated_data


@api_view(["GET"])
def meta(request):
    run = PipelineRun.objects.order_by("-id").first()
    ready = run is not None and predictor_path(Path(settings.MODEL_DIR)).exists() and store.count(store.AD_NAMES) > 0
    return Response({
        "ready": ready,
        "llm_enabled": llm.enabled(),
        "options": {"industry": INDUSTRIES, "shape": SHAPES, "os_type": OS_TYPES, "start_quarter": QUARTERS,
                    "rejoin_type": REJOIN_TYPES, "start_time": START_TIMES,
                    "goal": [{"value": k, "label": v} for k, v in GOALS.items()]},
        "method": run.chosen_method if run else None,
        "trained_at": run.created_at if run else None,
    })


@api_view(["POST"])
def recommend(request):
    data = dict(_valid(RecommendIn, request.data))
    goal, budget = data.pop("goal"), data.pop("budget", None)
    notes = []
    if not data.get("industry"):
        c = classifier.classify(data["name"])
        data["industry"] = c["industry"] if c["industry"] in INDUSTRIES else "커머스/유통"
        notes.append(f"산업군은 광고명을 보고 {agent.with_ro(data['industry'])} 분류했어요.")
    return Response({**rec.recommend(data, goal=goal, budget=budget), "assumptions": notes})


@api_view(["POST"])
def plan(request):
    return Response(agent.plan(_valid(PlanIn, request.data)["message"]))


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
        "run": {"kept_variables": run.kept_variables, "method": run.chosen_method, "n_rows": run.n_rows,
                "summary": run.summary, "trained_at": run.created_at},
        "tests": list(HypothesisTest.objects.values()),
        "evals": list(MethodEval.objects.values()),
        "policies": list(PolicyEval.objects.values()),
        "classifier": list(ClassifierEval.objects.values("method", "n", "accuracy", "macro_f1", "per_class",
                                                         "mistakes")),
        "docs": list(ReportDoc.objects.order_by("kind", "doc_id").values("doc_id", "kind", "title")),
    })
