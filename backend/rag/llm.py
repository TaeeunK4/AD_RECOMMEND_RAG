"""LLM 호출 (OpenAI 호환 경로). 키가 없거나 호출이 실패하면 None을 돌려주고, 호출한 쪽이 LLM 없이 처리한다."""

import logging

from django.conf import settings

log = logging.getLogger(__name__)
_client = None


def enabled() -> bool:
    return bool(settings.LLM["api_key"])


def _get_client():
    global _client
    if _client is None:
        from openai import OpenAI
        _client = OpenAI(api_key=settings.LLM["api_key"], base_url=settings.LLM["base_url"],
                         timeout=settings.LLM["timeout"], max_retries=1)
    return _client


def complete(system: str, user: str, max_tokens: int = 400) -> str | None:
    if not enabled():
        return None
    try:
        res = _get_client().chat.completions.create(
            model=settings.LLM["model"], temperature=0, max_tokens=max_tokens,
            messages=[{"role": "system", "content": system}, {"role": "user", "content": user}])
        return (res.choices[0].message.content or "").strip()
    except Exception as e:                       # 네트워크 · 키 · 한도 오류는 LLM 없이 진행
        log.warning("LLM 호출 실패: %s", type(e).__name__)
        return None
