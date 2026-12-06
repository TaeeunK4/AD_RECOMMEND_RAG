"""요청 검증."""

from rest_framework import serializers

from ads.models import INDUSTRIES, LIMIT_TYPES, OS_TYPES, QUARTERS, REJOIN_TYPES


class RecommendIn(serializers.Serializer):
    industry = serializers.ChoiceField(INDUSTRIES)
    os_type = serializers.ChoiceField(OS_TYPES)
    start_quarter = serializers.ChoiceField(QUARTERS)
    rejoin_type = serializers.ChoiceField(REJOIN_TYPES, default="NONE")
    limit_type = serializers.ChoiceField(LIMIT_TYPES, default="LIMITED")
    goal = serializers.ChoiceField(["cvr", "eff", "ats"], default="cvr")
    budget = serializers.IntegerField(min_value=0, max_value=10_000_000_000, required=False, allow_null=True)


class ClassifyIn(serializers.Serializer):
    name = serializers.CharField(max_length=200, trim_whitespace=True)
    use_llm = serializers.BooleanField(default=True)


class AskIn(serializers.Serializer):
    question = serializers.CharField(max_length=500, trim_whitespace=True)
    context = serializers.CharField(max_length=500, required=False, allow_blank=True, default="")
