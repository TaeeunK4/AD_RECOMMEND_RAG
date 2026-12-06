"""광고명 정리: 분류에 방해되는 수식어를 지우고 핵심 아이템 이름만 남긴다."""

import re

NOISE = [
    r"\[[^\]]*\]",                     # [정답입력], [이벤트]
    r"\(신규\)", r"\(\d+\)",
    r"\(플레이스 보고 퀴즈 맞추기\)",
    r"검색 후 정답입력", r"클릭후 \d+ 맞추기", r"판매자더보기 클릭", r"맞추기",
    r"_\d+", r"\b\d{1,2}\.\d{1,2}\b",   # 숫자 코드, 날짜
]
_PATTERN = re.compile("|".join(NOISE))


def clean_name(name: str) -> str:
    cleaned = " ".join(_PATTERN.sub(" ", name).split())
    return cleaned or name.strip()
