"""요청 검증."""

from rest_framework import serializers

from ads.models import GOALS, INDUSTRIES, OS_TYPES, QUARTERS, REJOIN_TYPES, SHAPES, START_TIMES


class RecommendIn(serializers.Serializer):
    name = serializers.CharField(max_length=200, trim_whitespace=True)
    industry = serializers.ChoiceField(INDUSTRIES, required=False, allow_null=True, allow_blank=True)
    shape = serializers.ChoiceField(SHAPES)
    os_type = serializers.ChoiceField(OS_TYPES)
    start_quarter = serializers.ChoiceField(QUARTERS)
    rejoin_type = serializers.ChoiceField(REJOIN_TYPES, default="NONE")
    start_time = serializers.ChoiceField(START_TIMES, default="AFTERNOON")
    goal = serializers.ChoiceField(list(GOALS), default="cvr")
    budget = serializers.IntegerField(min_value=0, max_value=10_000_000_000, required=False, allow_null=True)


class PlanIn(serializers.Serializer):
    message = serializers.CharField(max_length=1000, trim_whitespace=True)


class ClassifyIn(serializers.Serializer):
    name = serializers.CharField(max_length=200, trim_whitespace=True)
    use_llm = serializers.BooleanField(default=True)


class AskIn(serializers.Serializer):
    question = serializers.CharField(max_length=500, trim_whitespace=True)
    context = serializers.CharField(max_length=500, required=False, allow_blank=True, default="")
