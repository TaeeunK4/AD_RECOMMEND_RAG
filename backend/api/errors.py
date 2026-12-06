"""오류 응답 형식 통일: {"error": {"code", "message"}}"""

from rest_framework.views import exception_handler as drf_handler

from ads.recommend import NotReady
from rag.classifier import NoIndex
from rest_framework.response import Response


def exception_handler(exc, context):
    if isinstance(exc, (NotReady, NoIndex)):
        return Response({"error": {"code": "NOT_READY",
                                   "message": "학습 결과가 아직 없어요. python manage.py bootstrap을 먼저 실행해 주세요."}},
                        status=503)
    response = drf_handler(exc, context)
    if response is not None:
        detail = response.data
        message = detail.get("detail") if isinstance(detail, dict) and "detail" in detail else detail
        response.data = {"error": {"code": getattr(exc, "default_code", "error").upper(), "message": message}}
    return response
