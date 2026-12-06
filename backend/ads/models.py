"""광고 · 성과 데이터와 학습 결과."""

from django.db import models

INDUSTRIES = ["금융/보험", "커머스/유통", "서비스", "게임", "교육/공공", "뷰티/헬스", "F&B/식품", "가전/가구"]
INDUSTRY_OTHER = "기타"
ALL_INDUSTRIES = INDUSTRIES + [INDUSTRY_OTHER]
OS_TYPES = ["WEB", "ANDROID", "IOS"]
QUARTERS = ["1Q", "2Q", "3Q", "4Q"]
REJOIN_TYPES = ["NONE", "ADS_CODE_DAILY_UPDATE", "REJOINABLE"]
LIMIT_TYPES = ["UNLIMITED", "LIMITED"]
SHAPES = ["퀴즈형", "클릭형", "참여형", "실행형", "설치형", "구매형"]
START_TIMES = ["EARLY MORNING", "MORNING", "AFTERNOON", "EVENING"]

LABEL_VARIABLES = {
    "industry": INDUSTRIES,
    "os_type": OS_TYPES,
    "start_quarter": QUARTERS,
    "rejoin_type": REJOIN_TYPES,
    "limit_type": LIMIT_TYPES,
}
TARGETS = ["cvr", "eff", "ats"]
AD_FEATURES = ["industry", "os_type", "start_quarter", "rejoin_type", "start_time", "shape"]
GOALS = {"cvr": "전환율(CVR)", "eff": "비용 효율(1000원당 전환)"}


class Ad(models.Model):
    key = models.IntegerField(primary_key=True)
    name = models.CharField(max_length=200)
    item = models.CharField(max_length=100)
    industry = models.CharField(max_length=20)
    shape = models.CharField(max_length=20)
    os_type = models.CharField(max_length=10)
    rejoin_type = models.CharField(max_length=30)
    limit_type = models.CharField(max_length=10)
    start_quarter = models.CharField(max_length=2)
    start_time = models.CharField(max_length=20)
    start_date = models.DateField()
    split = models.CharField(max_length=5)
    period = models.CharField(max_length=5, default="")
    item_seen = models.BooleanField(default=False)
    truth = models.JSONField(default=dict)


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
    kept_variables = models.JSONField(default=list)
    chosen_method = models.CharField(max_length=20, default="")
    n_rows = models.IntegerField(default=0)
    summary = models.JSONField(default=dict)


class HypothesisTest(models.Model):
    iv = models.CharField(max_length=20)
    dv = models.CharField(max_length=10)
    method = models.CharField(max_length=20)
    p_value = models.FloatField()
    effect_size_type = models.CharField(max_length=20)
    effect_size = models.FloatField()
    rejected = models.BooleanField()
    effect_label = models.CharField(max_length=12)


class MethodEval(models.Model):
    method = models.CharField(max_length=20)
    subset = models.CharField(max_length=10)
    n_ads = models.IntegerField()
    n_cells = models.IntegerField()
    rmse = models.FloatField()
    logloss = models.FloatField()
    top1 = models.FloatField(null=True)
    coverage = models.FloatField(null=True)


class PolicyEval(models.Model):
    policy = models.CharField(max_length=20)
    ratio = models.FloatField()
    conversions = models.FloatField()
    curve = models.JSONField(default=list)


class ReportDoc(models.Model):
    doc_id = models.CharField(max_length=60, primary_key=True)
    kind = models.CharField(max_length=20)
    title = models.CharField(max_length=120)
    body = models.TextField()


class ClassifierEval(models.Model):
    method = models.CharField(max_length=20)
    n = models.IntegerField()
    accuracy = models.FloatField()
    macro_f1 = models.FloatField()
    per_class = models.JSONField(default=dict)
    mistakes = models.JSONField(default=list)
    created_at = models.DateTimeField(auto_now_add=True)
