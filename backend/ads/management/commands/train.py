"""가설 검정 → 군집 → 군집별 모델 → 조건별 예측 → 분석 문서."""

from django.conf import settings
from django.core.management.base import BaseCommand

from ads.pipeline.run import run


class Command(BaseCommand):
    help = "분석 · 학습 실행"

    def handle(self, *args, **opts):
        result = run(model_dir=settings.MODEL_DIR, log=self.stdout.write)
        self.stdout.write(f"완료: 변수 {result.kept_variables}, 군집 {result.n_clusters}개, {result.n_rows:,}행")
