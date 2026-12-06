"""RAG 색인: 광고명 색인 → 분류 평가 → 분석 문서 색인 (평가 결과 문서까지 포함)."""

from django.core.management.base import BaseCommand

from rag import indexing


class Command(BaseCommand):
    help = "RAG 색인 · 분류 평가"

    def add_arguments(self, parser):
        parser.add_argument("--skip-eval", action="store_true")

    def handle(self, *args, skip_eval, **opts):
        self.stdout.write(f"광고명 색인 {indexing.index_ad_names():,}건")
        if not skip_eval:
            indexing.evaluate(log=self.stdout.write)
        self.stdout.write(f"분석 문서 색인 {indexing.index_report_docs()}건")
