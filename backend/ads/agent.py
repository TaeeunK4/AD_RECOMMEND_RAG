"""자연어 광고 설명 → 조건 추출(LLM) → 추천 계산 → 쉬운 설명(LLM).

LLM은 숫자를 만들지 않는다. 설명에 나온 숫자가 계산 결과에 없는 값이면 설명을 버리고 정해진 문장으로 바꾼다.
"""

import json
import re
from datetime import date

from ads.models import GOALS, INDUSTRIES, OS_TYPES, QUARTERS, REJOIN_TYPES, SHAPES, START_TIMES
from ads.recommend import recommend
from rag import classifier, llm

TIME_KO = {"EARLY MORNING": "새벽", "MORNING": "오전", "AFTERNOON": "오후", "EVENING": "저녁"}
FIELDS = {"industry": INDUSTRIES, "shape": SHAPES, "os_type": OS_TYPES, "start_quarter": QUARTERS,
          "rejoin_type": REJOIN_TYPES, "start_time": START_TIMES, "goal": list(GOALS)}
DEFAULTS = {"shape": "클릭형", "os_type": "ANDROID", "rejoin_type": "NONE", "start_time": "AFTERNOON", "goal": "cvr"}
ASSUMED = {"shape": "광고 형태는", "os_type": "OS는", "rejoin_type": "재참여 유형은", "start_time": "시작 시간은",
           "goal": "목표는"}
SHOWN = {"NONE": "없음(NONE)", "ANDROID": "안드로이드", **TIME_KO}
NUMBER = re.compile(r"\d[\d,]*(?:\.\d+)?")

EXTRACT = f"""광고 집행 요청에서 조건을 뽑아 JSON 하나만 출력해. 설명이나 코드 블록 없이 JSON만.
키와 허용 값:
- name: 광고 이름(상품명 중심, 문장 그대로 말고 짧게)
- industry: {INDUSTRIES} 중 하나, 모르면 null
- shape: {SHAPES} 중 하나 (퀴즈 · 정답 맞추기 → 퀴즈형, 앱 설치 → 설치형, 구매 → 구매형, 회원가입 · 신청 → 참여형, 실행 · 접속 → 실행형, 클릭 · 방문 → 클릭형), 모르면 null
- os_type: {OS_TYPES} 중 하나 (안드로이드 → ANDROID, 아이폰 → IOS, 웹 · PC → WEB), 모르면 null
- start_quarter: {QUARTERS} 중 하나 (월로 말하면 분기로 바꿈), 모르면 null
- rejoin_type: {REJOIN_TYPES} 중 하나, 모르면 null
- start_time: {START_TIMES} 중 하나 (새벽 · 오전 · 오후 · 저녁), 모르면 null
- goal: "cvr"(전환율) 또는 "eff"(비용 대비 전환, 가성비), 모르면 null
- budget: 총 예산(원, 정수), 없으면 null"""

EXPLAIN = """너는 광고 집행을 도와주는 동료야. [계산 결과]만 보고 한국어 해요체로 3~4문장 설명해.
- 어느 매체를 왜 먼저 쓰면 좋은지, 예측이 얼마나 확실한지(범위), 첫날 예산을 어떻게 나누면 좋은지 말해.
- 숫자는 [계산 결과]에 적힌 값을 그대로만 써. 새로 계산하거나 반올림을 바꾸지 마.
- 비슷한 과거 광고가 있으면 그 덕분에 예측이 어떻게 달라졌는지 한 문장으로 말해.
- 가정한 조건이 있으면 마지막에 짧게 알려 줘.
- 마크다운 기호(*, #) 없이 문장으로만 써."""


def with_ro(word: str) -> str:
    """받침이 있으면 '으로', 없거나 ㄹ이면 '로'. 괄호 안 영문은 건너뛴다."""
    last = re.sub(r"\([^)]*\)$", "", word)[-1:]
    jong = (ord(last) - 0xAC00) % 28 if "가" <= last <= "힣" else 0
    return f"{word}{'으로' if jong not in (0, 8) else '로'}"


class LLMUnavailable(Exception):
    pass


def _parse_json(text: str | None) -> dict:
    if not text:
        return {}
    m = re.search(r"\{.*\}", text, re.S)
    try:
        return json.loads(m.group(0)) if m else {}
    except json.JSONDecodeError:
        return {}


def current_quarter(today: date | None = None) -> str:
    return QUARTERS[((today or date.today()).month - 1) // 3]


def extract(message: str) -> tuple[dict, list[str]]:
    """(광고 조건 + goal + budget, 가정한 내용)"""
    raw = _parse_json(llm.complete(EXTRACT, message, max_tokens=300))
    ad, notes = {}, []
    for key, allowed in FIELDS.items():
        value = raw.get(key)
        if value in allowed:
            ad[key] = value
        elif key == "industry":
            ad[key] = None
        elif key == "start_quarter":
            ad[key] = current_quarter()
            notes.append(f"시작 분기는 이번 분기({ad[key]})로 가정했어요.")
        else:
            ad[key] = DEFAULTS[key]
            shown = SHOWN.get(ad[key], GOALS.get(ad[key], ad[key]))
            notes.append(f"{ASSUMED[key]} {with_ro(shown)} 가정했어요.")
    ad["name"] = str(raw.get("name") or message)[:200]
    budget = raw.get("budget")
    ad["budget"] = int(budget) if isinstance(budget, (int, float)) and budget > 0 else None
    return ad, notes


def facts_text(res: dict, notes: list[str]) -> str:
    """설명에 쓸 수 있는 숫자를 모두 이 문자열에 담는다."""
    pct = lambda v: f"{v * 100:.1f}%"
    lines = [f"광고: {res['ad']['name']} ({res['ad']['industry']}, {res['ad']['shape']}, {res['ad']['os_type']})",
             f"목표: {res['goal_label']}"]
    for r in res["media"][:3]:
        line = (f"{r['rank']}위 {r['mda']}: 예측 전환율 {pct(r['cvr'])} (80% 범위 {pct(r['cvr_lo'])}~{pct(r['cvr_hi'])}), "
                f"1000원당 전환 {r['eff']}, 최선일 확률 {round(r['p_best'] * 100)}%, 첫날 예산 비중 {r['share']}%")
        if r["budget"]:
            line += f" ({r['budget']:,}원)"
        lines.append(line)
    nb = res["neighbors"]
    if nb["items"] and abs(nb["lift_pp"]) < 0.5:
        lines.append("비슷한 과거 광고 보정: 같은 조건 평균과 성과가 비슷해서 예측이 거의 달라지지 않았어요")
    elif nb["items"]:
        lines.append(f"비슷한 과거 광고 보정: 1위 매체 예측 전환율이 같은 조건 평균보다 {nb['lift_pp']}%p "
                     + ("높아졌어요" if nb["lift_pp"] >= 0 else "낮아졌어요")
                     + (" (같은 상품으로 보이는 과거 광고가 있음)" if nb["supported"] else " (아주 비슷한 과거 광고는 없음)"))
    lines += notes
    return "\n".join(lines)


def template(res: dict, notes: list[str]) -> str:
    top = res["media"][0]
    text = (f"{top['mda']} 매체의 예측 전환율이 {top['cvr'] * 100:.1f}%로 가장 높아요. "
            f"80% 범위는 {top['cvr_lo'] * 100:.1f}~{top['cvr_hi'] * 100:.1f}%예요. "
            "첫날은 " + ", ".join(f"{r['mda']} {r['share']}%" for r in res["allocation"])
            + "로 나누고, 성과가 들어오면 매일 다시 나눠 보세요.")
    return " ".join([text] + notes)


def check_numbers(text: str, facts: str) -> list[str]:
    """설명에 나온 숫자 중 계산 결과에 없는 것"""
    allowed = {n.replace(",", "") for n in NUMBER.findall(facts)} | {str(i) for i in range(1, 13)}
    return [n for n in NUMBER.findall(text) if n.replace(",", "") not in allowed]


def plan(message: str) -> dict:
    if not llm.enabled():
        raise LLMUnavailable()
    ad, notes = extract(message)
    goal, budget = ad.pop("goal"), ad.pop("budget")
    if ad["industry"] is None:
        c = classifier.classify(ad["name"])
        ad["industry"] = c["industry"] if c["industry"] in INDUSTRIES else "커머스/유통"
        notes.append(f"산업군은 광고명을 보고 {with_ro(ad['industry'])} 분류했어요.")
    res = recommend(ad, goal=goal, budget=budget)
    facts = facts_text(res, notes)
    text = llm.complete(EXPLAIN, f"[계산 결과]\n{facts}", max_tokens=500)
    text = re.sub(r"[*#`]", "", text).strip() if text else text
    bad = check_numbers(text, facts) if text else []
    source = "llm" if text and not bad else "template"
    return {"parsed": {**ad, "goal": goal, "budget": budget}, "assumptions": notes, "result": res,
            "explanation": text if source == "llm" else template(res, notes),
            "explanation_source": source, "rejected_numbers": bad}
