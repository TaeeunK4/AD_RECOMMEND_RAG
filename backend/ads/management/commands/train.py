"""가설 검정 → 신규 광고 예측 평가 · 서비스 방법 선택 → 예산 배분 시뮬레이션 → 분석 문서."""

from django.conf import settings
from django.core.management.base import BaseCommand

from ads.pipeline.run import run


class Command(BaseCommand):
    help = "분석 · 학습 · 평가 실행"

    def add_arguments(self, parser):
        parser.add_argument("--seeds", type=int, default=5, help="예산 배분 시뮬레이션 반복 수")

    def handle(self, *args, seeds, **opts):
        result = run(model_dir=settings.MODEL_DIR, log=self.stdout.write, seeds=seeds)
        self.stdout.write(f"완료: 서비스 방법 {result.chosen_method}, 분석 {result.n_rows:,}행")
