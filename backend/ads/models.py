"""광고 데이터와 분석 결과 모델.

- Ad: 광고 1건. 산업군 정답이 있어 분류 정확도를 잴 수 있다.
- Report: 광고 × 매체 × 날짜 성과. CVR = 전환/클릭, EFF = 1000원당 전환, ATS = 목표 대비 달성률
- 나머지는 학습 명령이 만드는 분석 결과와 RAG 문서.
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
TARGETS = ["cvr", "eff", "ats"]                          # 종속 변수 · 예측 대상
FEATURES = ["shape", "mda", "start_time"]                # 군집 안에서 추천할 집행 조건


class Ad(models.Model):
    key = models.IntegerField(primary_key=True)
    name = models.CharField(max_length=200)
    industry = models.CharField(max_length=20)            # 정답 (가상 데이터)
    shape = models.CharField(max_length=20)
    os_type = models.CharField(max_length=10)
    rejoin_type = models.CharField(max_length=30)
    limit_type = models.CharField(max_length=10)
    start_quarter = models.CharField(max_length=2)
    start_time = models.CharField(max_length=20)
    contract_price = models.IntegerField()
    split = models.CharField(max_length=5)                # train / test (분류 색인 · 평가용)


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
    kept_variables = models.JSONField(default=list)       # 검정을 통과해 라벨에 쓴 변수
    n_clusters = models.IntegerField(default=0)
    n_rows = models.IntegerField(default=0)
    summary = models.JSONField(default=dict)


class HypothesisTest(models.Model):
    iv = models.CharField(max_length=20)
    dv = models.CharField(max_length=10)
    method = models.CharField(max_length=20)              # ANOVA / Welch ANOVA / Kruskal-Wallis
    p_value = models.FloatField()
    effect_size_type = models.CharField(max_length=20)
    effect_size = models.FloatField()
    rejected = models.BooleanField()
    effect_label = models.CharField(max_length=12)        # VERY SMALL / SMALL / MEDIUM / LARGE


class MasterLabel(models.Model):
    label = models.IntegerField(primary_key=True)
    combo = models.JSONField()                            # {변수: 값} (검정을 통과한 변수만)
    cluster = models.IntegerField(null=True)              # 데이터가 없는 조합은 None
    n_rows = models.IntegerField(default=0)
    avg_cvr = models.FloatField(null=True)
    avg_eff = models.FloatField(null=True)
    avg_ats = models.FloatField(null=True)


class ClusterProfile(models.Model):
    cluster = models.IntegerField(primary_key=True)
    n_labels = models.IntegerField()
    n_rows = models.IntegerField()
    avg_cvr = models.FloatField()
    avg_eff = models.FloatField()
    avg_ats = models.FloatField()
    summary = models.CharField(max_length=200)            # "CVR 높음 · 효율 낮음" 같은 한 줄 설명
    top_values = models.JSONField(default=dict)           # 변수별 많이 나온 값


class ClusterModel(models.Model):
    cluster = models.IntegerField()
    target = models.CharField(max_length=10)
    n_train = models.IntegerField()
    rmse_val = models.FloatField()
    rmse_baseline = models.FloatField()                   # 평균값으로만 예측했을 때
    constant = models.BooleanField(default=False)         # 값이 하나뿐이라 상수로 대체


class Prediction(models.Model):
    cluster = models.IntegerField(db_index=True)
    shape = models.CharField(max_length=20)
    mda = models.CharField(max_length=5)
    start_time = models.CharField(max_length=20)
    pred_cvr = models.FloatField()
    pred_eff = models.FloatField()
    pred_ats = models.FloatField()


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
