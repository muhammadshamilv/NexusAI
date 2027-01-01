from rest_framework import serializers


class LabelInput(serializers.Serializer):
    observation_id = serializers.UUIDField()
    upper_type = serializers.CharField(max_length=20)
    lower_type = serializers.CharField(max_length=20)
    carried = serializers.CharField(max_length=20)
    headwear = serializers.CharField(max_length=20)
    sentence = serializers.CharField(max_length=300, required=False, allow_blank=True, default="")
