from rest_framework import serializers

from .models import CaseCategory, CaseStatus


class CreateCaseInput(serializers.Serializer):
    title = serializers.CharField(max_length=150)
    category = serializers.ChoiceField(choices=CaseCategory.choices)
    scene_name = serializers.CharField(max_length=200)
    scene_latitude = serializers.FloatField(
        min_value=-90, max_value=90, required=False, allow_null=True
    )
    scene_longitude = serializers.FloatField(
        min_value=-180, max_value=180, required=False, allow_null=True
    )
    incident_start = serializers.DateTimeField()
    incident_end = serializers.DateTimeField(required=False, allow_null=True)

    def validate(self, attrs):
        start, end = attrs.get("incident_start"), attrs.get("incident_end")
        if start and end and end < start:
            raise serializers.ValidationError("The incident cannot end before it starts.")
        return attrs


class UpdateCaseInput(CreateCaseInput):
    """Every field is optional here (used with partial=True). Status can change too."""

    status = serializers.ChoiceField(choices=CaseStatus.choices, required=False)


class AddMemberInput(serializers.Serializer):
    email = serializers.CharField(max_length=254)
    is_lead = serializers.BooleanField(required=False, default=False)
