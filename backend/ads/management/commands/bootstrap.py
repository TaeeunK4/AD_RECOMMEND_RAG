"""처음 한 번: DB 준비 → 가상 데이터 → 학습 → 색인 · 평가."""

from django.core.management import call_command
from django.core.management.base import BaseCommand


class Command(BaseCommand):
    help = "전체 준비"

    def handle(self, *args, **opts):
        for name in ("migrate", "generate_data", "train", "index"):
            self.stdout.write(self.style.MIGRATE_HEADING(f"▶ {name}"))
            call_command(name, verbosity=0) if name == "migrate" else call_command(name)
