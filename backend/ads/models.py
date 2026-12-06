"""광고 데이터와 분석 결과 모델.

- Ad: 광고 1건. 산업군 · 상품 정답이 있어 분류와 예측을 평가할 수 있다.
- Report: 광고 × 매체 × 날짜 성과. CVR = 전환/클릭, EFF = 광고비 1000원당 전환, ATS = 목표 대비 달성률
- 나머지는 학습 명령이 만드는 평가 결과와 RAG 문서.
"""

from django.db import models

INDUSTRIES = ["금융/보험", "커머스/유통", "서비스", "게임", "교육/공공", "뷰티/헬스", "F&B/식품", "가전/가구"]
INDUSTRY_OTHER = "기타"
ALL_INDUSTRIES = INDUSTRIES + [INDUSTRY_OTHER]          # 산업군 분류 라벨 9종
OS_TYPES = ["WEB", "ANDROID", "IOS"]
QUARTERS = ["1Q", "2Q", "3Q", "4Q"]
REJOIN_TYPES = ["NONE", "ADS_CODE_DAILY_UPDATE", "REJOINABLE"]
LIMIT_TYPES = ["UNLIMITED", "LIMITED"]
SHAPES = ["퀴즈형", "클릭형", "참여형", "실행형", "설치형", "구매형"]
START_TIMES = ["EARLY MORNING", "MORNING", "AFTERNOON", "EVENING"]

# 가설 검정 대상 변수
LABEL_VARIABLES = {
    "industry": INDUSTRIES,
    "os_type": OS_TYPES,
    "start_quarter": QUARTERS,
    "rejoin_type": REJOIN_TYPES,
    "limit_type": LIMIT_TYPES,
}
TARGETS = ["cvr", "eff", "ats"]                          # 가설 검정의 종속 변수
AD_FEATURES = ["industry", "os_type", "start_quarter", "rejoin_type", "start_time", "shape"]
GOALS = {"cvr": "전환율(CVR)", "eff": "비용 효율(1000원당 전환)"}


class Ad(models.Model):
    key = models.IntegerField(primary_key=True)
    name = models.CharField(max_length=200)
    item = models.CharField(max_length=100)               # 상품 (가상 데이터 정답)
    industry = models.CharField(max_length=20)            # 정답 (가상 데이터)
    shape = models.CharField(max_length=20)
    os_type = models.CharField(max_length=10)
    rejoin_type = models.CharField(max_length=30)
    limit_type = models.CharField(max_length=10)
    start_quarter = models.CharField(max_length=2)
    start_time = models.CharField(max_length=20)
    start_date = models.DateField()
    split = models.CharField(max_length=5)                # train / test (산업군 분류 색인 · 평가)
    period = models.CharField(max_length=5, default="")   # past / new (성과 예측 학습 · 평가)
    item_seen = models.BooleanField(default=False)        # 신규 광고의 상품이 과거에 있었나
    truth = models.JSONField(default=dict)                # 매체별 정답 로짓 · 클릭당 비용 (시뮬레이션 전용)


class Report(models.Model):
    ad = models.ForeignKey(Ad, on_delete=models.CASCADE, related_name="reports")
    mda = models.CharField(max_length=5)
    date = models.DateField()
    clicks = models.IntegerField()
    turns = models.IntegerField()
    adv_cost = models.IntegerField()
    cvr = models.FloatField()
    eff = models.FloatField()
    ats = models.FloatField()


class PipelineRun(models.Model):
    created_at = models.DateTimeField(auto_now_add=True)
    kept_variables = models.JSONField(default=list)       # 가설 검정에서 의미 있게 나온 변수
    chosen_method = models.CharField(max_length=20, default="")
    n_rows = models.IntegerField(default=0)
    summary = models.JSONField(default=dict)              # 분할 크기, 불확실성 값, 정책 등


class HypothesisTest(models.Model):
    iv = models.CharField(max_length=20)
    dv = models.CharField(max_length=10)
    method = models.CharField(max_length=20)              # ANOVA / Welch ANOVA / Kruskal-Wallis
    p_value = models.FloatField()
    effect_size_type = models.CharField(max_length=20)
    effect_size = models.FloatField()
    rejected = models.BooleanField()
    effect_label = models.CharField(max_length=12)        # VERY SMALL / SMALL / MEDIUM / LARGE


class MethodEval(models.Model):
    """신규 광고 성과 예측 평가. subset: all / seen(재집행) / unseen(신상품)"""
    method = models.CharField(max_length=20)
    subset = models.CharField(max_length=10)
    n_ads = models.IntegerField()
    n_cells = models.IntegerField()
    rmse = models.FloatField()
    logloss = models.FloatField()
    top1 = models.FloatField(null=True)                   # 매체 1순위 적중률
    coverage = models.FloatField(null=True)               # 80% 범위 포함률 (서비스 방법만)


class PolicyEval(models.Model):
    """예산 배분 시뮬레이션. 최적 배분 대비 전환 비율과 일차별 누적 곡선."""
    policy = models.CharField(max_length=20)
    ratio = models.FloatField()
    conversions = models.FloatField()
    curve = models.JSONField(default=list)


class ReportDoc(models.Model):
    """RAG 분석 Q&A 문서. 학습 결과에서 만든다."""
    doc_id = models.CharField(max_length=60, primary_key=True)
    kind = models.CharField(max_length=20)
    title = models.CharField(max_length=120)
    body = models.TextField()


class ClassifierEval(models.Model):
    method = models.CharField(max_length=20)              # knn / llm_rag / llm_zero
    n = models.IntegerField()
    accuracy = models.FloatField()
    macro_f1 = models.FloatField()
    per_class = models.JSONField(default=dict)
    mistakes = models.JSONField(default=list)             # 틀린 예 일부
    created_at = models.DateTimeField(auto_now_add=True)
