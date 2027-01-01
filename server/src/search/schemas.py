from rest_framework import serializers


class FeedbackInput(serializers.Serializer):
    observation_id = serializers.UUIDField()
    decision = serializers.ChoiceField(choices=["relevant", "irrelevant", "needs_review"])
    note = serializers.CharField(max_length=500, required=False, allow_blank=True, default="")


class SearchInput(serializers.Serializer):
    query = serializers.CharField(max_length=300)
    kind = serializers.ChoiceField(choices=["video", "image"], required=False, allow_null=True, default=None)
