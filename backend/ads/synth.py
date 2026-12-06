"""가상 광고 데이터 생성.

산업군 · OS · 분기는 세 지표 모두에, 한도 유형은 달성률에만, 재참여 유형은 아주 작게 영향을 준다.
광고 형태 · 매체 · 시작 시간은 군집 안에서 성과를 가르는 집행 조건이다.
광고명에는 "[정답입력]", "맞추기" 같은 수식어와 헷갈리는 사례(게임용PC → 가전/가구 등)를 섞는다.
평가용 광고는 학습용에 없는 아이템 이름만 쓴다. 같은 이름을 외워서 맞히는 것이 아니라 비슷한 의미를 찾는지 잰다.
"""

from dataclasses import dataclass
from datetime import date, timedelta

import numpy as np

from ads.models import (INDUSTRIES, INDUSTRY_OTHER, LIMIT_TYPES, OS_TYPES, QUARTERS, REJOIN_TYPES, SHAPES,
                        START_TIMES)

# ── 광고명 재료 (가상 상호) ──
ITEMS = {
    "금융/보험": ["한빛은행 첫 적금", "누리카드 연회비 캐시백", "온새미증권 계좌개설", "다온생명 실손보험 상담", "모아페이 간편결제",
                "새봄저축은행 예금", "한결카드 신규발급", "바로대출 한도조회", "든든화재 자동차보험", "이음캐피탈 상담신청",
                "푸른은행 청년통장", "누리페이 송금", "하나로증권 주식 이벤트", "미래보험 운전자보험", "가온카드 포인트 적립"],
    "커머스/유통": ["스마트폰 케이스", "차량용 방향제", "자동차 매트", "택배테이프 1개", "무선이어폰 케이스", "강아지 배변패드",
                  "여성 니트 가디건", "남성 운동화", "주방 수세미 세트", "노트북 파우치", "화장대 정리함", "휴대폰 보호필름",
                  "오픈마켓 특가전", "핸드메이드 키링", "캠핑 의자"],
    "서비스": ["원주꽃집 꽃배달", "보드게임카페 이용권", "법무법인 무료상담", "세무사 종합소득세 상담", "펜션 예약", "이사 견적 비교",
             "청소 대행 서비스", "사진관 프로필 촬영", "자동차 정비 예약", "방탈출 카페", "중고차 시세조회 앱", "번역 플랫폼 가입",
             "숙박 앱 할인쿠폰", "반려견 미용 예약", "클라우드 저장공간"],
    "게임": ["블록 퍼즐 게임", "판타지 RPG 사전예약", "모바일 MMORPG 레벨 달성", "캐주얼 머지 게임", "농장 키우기 게임",
           "방치형 RPG 설치", "슈팅 게임 튜토리얼 완료", "카드 배틀 게임", "레이싱 게임 10판", "퍼즐 어드벤처 스테이지 5",
           "전략 시뮬레이션 사전등록", "리듬 게임 설치", "디펜스 게임 3일 접속", "낚시 게임 레벨 20", "MMORPG 서버 오픈"],
    "교육/공공": ["건설기초안전교육", "토익 인강 무료체험", "공무원 학원 설명회", "코딩 부트캠프 상담", "자격증 기출문제 앱",
              "구청 청년정책 설문", "영어회화 1개월 체험", "수학 학원 레벨테스트", "평생교육원 수강신청", "지자체 일자리 박람회",
              "컴퓨터활용능력 강의", "어린이 독서 프로그램", "시청 민원 앱 설치", "한국사 검정 강의", "직업훈련 국비지원"],
    "뷰티/헬스": ["미추홀구정형외과", "수분 크림 샘플", "다이어트 유산균", "생리대 체험팩", "기저귀 샘플 신청", "탈모 샴푸",
              "치과 스케일링 예약", "비타민 정기구독", "피부과 상담 예약", "선크림 1+1", "홈트레이닝 앱", "콜라겐 젤리",
              "한의원 다이어트 상담", "헤어 에센스", "눈 영양제"],
    "F&B/식품": ["첨단 파스타 맛집", "치킨 프랜차이즈 쿠폰", "제주 감귤 10kg", "한우 선물세트", "카페 아메리카노 쿠폰", "냉동 만두",
               "샐러드 정기배송", "쌀 20kg 특가", "수제 버거 할인", "떡볶이 밀키트", "콤부차 음료", "베이커리 케이크 예약",
               "곱창 맛집 리뷰", "편의점 도시락 쿠폰", "견과류 한 줌"],
    "가전/가구": ["게임용PC 조립", "로봇청소기 체험단", "공기청정기 렌탈", "전기차 시승 신청", "원목 식탁 세트", "4K 모니터",
              "식기세척기 상담", "안마의자 체험", "냉장고 교체 상담", "사무용 의자", "건조기 렌탈", "조립PC 견적",
              "침대 매트리스 체험", "에어컨 설치 예약", "산업용 제빙기"],
}
OTHER_ITEMS = ["오늘의 행운 번호", "정답 맞추고 포인트 받기", "이벤트 참여 확인", "출석 체크 보상", "랜덤 미션 도전"]
PREFIXES = ["", "", "", "[정답입력]", "[정답입력] ", "(신규)", "[이벤트]"]
SUFFIXES = ["", "", "", " 맞추기", " (플레이스 보고 퀴즈 맞추기)", " 검색 후 정답입력", " 클릭후 2080 맞추기",
            " 판매자더보기 클릭", "(3)", "_203403"]

# ── 성과에 주는 효과 (CVR은 비율, EFF는 단가에 반비례, ATS는 달성률) ──
CVR_BASE = {"금융/보험": 0.16, "커머스/유통": 0.30, "서비스": 0.25, "게임": 0.40, "교육/공공": 0.22,
            "뷰티/헬스": 0.28, "F&B/식품": 0.33, "가전/가구": 0.14, INDUSTRY_OTHER: 0.30}
PRICE_MULT = {"금융/보험": 2.2, "커머스/유통": 0.9, "서비스": 1.1, "게임": 1.3, "교육/공공": 0.8,
              "뷰티/헬스": 1.0, "F&B/식품": 0.7, "가전/가구": 1.8, INDUSTRY_OTHER: 0.6}
ATS_BASE = {"금융/보험": 0.55, "커머스/유통": 0.80, "서비스": 0.70, "게임": 0.90, "교육/공공": 0.65,
            "뷰티/헬스": 0.75, "F&B/식품": 0.85, "가전/가구": 0.50, INDUSTRY_OTHER: 0.80}
OS_CVR = {"WEB": -0.05, "ANDROID": 0.03, "IOS": 0.0}
OS_ATS = {"WEB": -0.08, "ANDROID": 0.04, "IOS": 0.02}
OS_PRICE = {"WEB": 1.25, "ANDROID": 0.85, "IOS": 1.0}
QUARTER_CVR = {"1Q": 0.0, "2Q": 0.02, "3Q": -0.03, "4Q": 0.05}
QUARTER_ATS = {"1Q": 0.0, "2Q": 0.03, "3Q": -0.05, "4Q": 0.06}
QUARTER_PRICE = {"1Q": 1.0, "2Q": 0.95, "3Q": 1.15, "4Q": 0.8}
REJOIN_CVR = {"NONE": 0.0, "ADS_CODE_DAILY_UPDATE": 0.002, "REJOINABLE": -0.002}   # 아주 작음
LIMIT_ATS = {"UNLIMITED": -0.12, "LIMITED": 0.08}
SHAPE_CVR = {"퀴즈형": 0.14, "클릭형": 0.10, "참여형": 0.03, "실행형": 0.0, "설치형": -0.05, "구매형": -0.12}
SHAPE_PRICE = {"퀴즈형": 30, "클릭형": 20, "참여형": 80, "실행형": 120, "설치형": 150, "구매형": 400}
TIME_CVR = {"EARLY MORNING": -0.04, "MORNING": 0.01, "AFTERNOON": 0.02, "EVENING": 0.04}
TIME_ATS = {"EARLY MORNING": -0.06, "MORNING": 0.0, "AFTERNOON": 0.02, "EVENING": 0.05}
N_MEDIA = 12
TEST_ITEMS = 3                    # 산업군마다 평가용으로만 쓰는 아이템 수 (기타는 1개)


@dataclass
class SynthData:
    ads: list[dict]
    reports: list[dict]


def split_items(industry: str) -> tuple[list[str], list[str]]:
    """(학습용 아이템, 평가용 아이템)"""
    if industry == INDUSTRY_OTHER:
        return OTHER_ITEMS[:-1], OTHER_ITEMS[-1:]
    return ITEMS[industry][:-TEST_ITEMS], ITEMS[industry][-TEST_ITEMS:]


def make_name(rng: np.random.Generator, industry: str, split: str) -> str:
    train, test = split_items(industry)
    item = rng.choice(test if split == "test" else train)
    name = f"{rng.choice(PREFIXES)}{item}{rng.choice(SUFFIXES)}"
    if rng.random() < 0.15:
        name += f" {rng.integers(1, 13)}.{rng.integers(1, 29)}"     # 날짜가 붙은 광고명
    return " ".join(name.split())


def generate(n_ads: int = 1600, seed: int = 42, start: date = date(2025, 1, 1)) -> SynthData:
    rng = np.random.default_rng(seed)
    media = [f"M{i:02d}" for i in range(1, N_MEDIA + 1)]
    media_cvr = dict(zip(media, rng.normal(0, 0.04, N_MEDIA)))
    media_ats = dict(zip(media, rng.normal(0, 0.05, N_MEDIA)))
    industries = INDUSTRIES + [INDUSTRY_OTHER]
    weights = np.array([1.0] * len(INDUSTRIES) + [0.25])

    ads, reports = [], []
    for key in range(1, n_ads + 1):
        industry = str(rng.choice(industries, p=weights / weights.sum()))
        split = "test" if rng.random() < 0.2 else "train"
        ad = {
            "key": key,
            "name": make_name(rng, industry, split),
            "industry": industry,
            "shape": str(rng.choice(SHAPES)),
            "os_type": str(rng.choice(OS_TYPES, p=[0.2, 0.5, 0.3])),
            "rejoin_type": str(rng.choice(REJOIN_TYPES)),
            "limit_type": str(rng.choice(LIMIT_TYPES, p=[0.35, 0.65])),
            "start_quarter": str(rng.choice(QUARTERS)),
            "start_time": str(rng.choice(START_TIMES)),
            "split": split,
        }
        price = (SHAPE_PRICE[ad["shape"]] * PRICE_MULT[industry] * OS_PRICE[ad["os_type"]]
                 * QUARTER_PRICE[ad["start_quarter"]] * rng.lognormal(0, 0.15))
        ad["contract_price"] = max(10, int(round(price, -1)))
        ads.append(ad)

        quarter_start = start + timedelta(days=91 * QUARTERS.index(ad["start_quarter"]))
        first_day = quarter_start + timedelta(days=int(rng.integers(0, 60)))
        for mda in rng.choice(media, size=int(rng.integers(2, 5)), replace=False):
            cvr_true = (CVR_BASE[industry] + OS_CVR[ad["os_type"]] + QUARTER_CVR[ad["start_quarter"]]
                        + REJOIN_CVR[ad["rejoin_type"]] + SHAPE_CVR[ad["shape"]] + media_cvr[mda]
                        + TIME_CVR[ad["start_time"]])
            ats_true = (ATS_BASE[industry] + OS_ATS[ad["os_type"]] + QUARTER_ATS[ad["start_quarter"]]
                        + LIMIT_ATS[ad["limit_type"]]
                        + media_ats[mda] + TIME_ATS[ad["start_time"]])
            for d in range(int(rng.integers(8, 16))):
                clicks = int(rng.poisson(rng.uniform(80, 400)))
                cvr = float(np.clip(cvr_true + rng.normal(0, 0.04), 0.01, 0.95))
                turns = int(rng.binomial(max(clicks, 1), cvr))
                if clicks == 0 or turns == 0:
                    continue
                unit = ad["contract_price"] * rng.lognormal(0, 0.1)
                adv_cost = max(1, int(turns * unit))
                reports.append({
                    "ad_id": key, "mda": str(mda), "date": first_day + timedelta(days=d),
                    "clicks": clicks, "turns": turns, "adv_cost": adv_cost,
                    "cvr": round(turns / clicks, 4),
                    "eff": round(turns / adv_cost * 1000, 4),
                    "ats": round(float(np.clip(ats_true + rng.normal(0, 0.08), 0.05, 1.5)), 4),
                })
    return SynthData(ads=ads, reports=reports)
