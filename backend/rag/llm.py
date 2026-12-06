"""OpenAI 호환 LLM 호출. 키가 없거나 실패하면 None을 돌려준다."""

import logging

from django.conf import settings

log = logging.getLogger(__name__)
_client = None
REASONING_HEADROOM = 1500  # 추론 토큰을 먼저 쓰는 모델이 답을 비우지 않게 둔 여유분


def enabled() -> bool:
    return bool(settings.LLM["api_key"])


def _get_client():
    global _client
    if _client is None:
        from openai import OpenAI
        # Anthropic 호환 경로는 키를 x-api-key 헤더로 받는다
        _client = OpenAI(api_key=settings.LLM["api_key"], base_url=settings.LLM["base_url"],
                         default_headers={"x-api-key": settings.LLM["api_key"]},
                         timeout=settings.LLM["timeout"], max_retries=1)
    return _client


def complete(system: str, user: str, max_tokens: int = 400) -> str | None:
    if not enabled():
        return None
    try:
        res = _get_client().chat.completions.create(
            model=settings.LLM["model"], max_tokens=max_tokens + REASONING_HEADROOM,
            messages=[{"role": "system", "content": system}, {"role": "user", "content": user}])
        text = (res.choices[0].message.content or "").strip()
        if not text:
            log.warning("LLM 응답이 비어 있음: finish_reason=%s", res.choices[0].finish_reason)
        return text or None
    except Exception as e:
        log.warning("LLM 호출 실패: %s", type(e).__name__)
        return None
