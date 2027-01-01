from rest_framework import serializers

from .models import Verdict


class CheckInput(serializers.Serializer):
    observation_id = serializers.UUIDField()
    part = serializers.ChoiceField(choices=["upper_colour", "lower_colour", "colour"])
    verdict = serializers.ChoiceField(choices=Verdict.choices)
    correct_value = serializers.CharField(max_length=20, required=False, allow_blank=True, default="")
