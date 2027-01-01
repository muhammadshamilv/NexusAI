from rest_framework import serializers

from .models import Decision


class ReviewInput(serializers.Serializer):
    decision = serializers.ChoiceField(choices=Decision.choices)
    note = serializers.CharField(max_length=500, required=False, allow_blank=True, default="")
