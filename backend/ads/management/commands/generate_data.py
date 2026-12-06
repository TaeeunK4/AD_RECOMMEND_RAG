"""가상 광고 데이터를 만들어 DB에 넣는다 (기존 광고 데이터는 지운다)."""

from django.core.management.base import BaseCommand
from django.db import transaction

from ads.models import Ad, Report
from ads.synth import generate


class Command(BaseCommand):
    help = "가상 광고 데이터 생성"

    def add_arguments(self, parser):
        parser.add_argument("--ads", type=int, default=1600)
        parser.add_argument("--seed", type=int, default=42)

    def handle(self, *args, ads, seed, **opts):
        data = generate(n_ads=ads, seed=seed)
        with transaction.atomic():
            Report.objects.all().delete()
            Ad.objects.all().delete()
            Ad.objects.bulk_create(Ad(**a) for a in data.ads)
            Report.objects.bulk_create((Report(**r) for r in data.reports), batch_size=5000)
        self.stdout.write(f"광고 {len(data.ads):,}건, 성과 {len(data.reports):,}행")
