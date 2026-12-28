from rest_framework import serializers

from rorapp.models.measure import Measure


class MeasureSerializer(serializers.ModelSerializer):
    class Meta:
        model = Measure
        fields = [
            "id",
            "motion",
            "type",
            "position",
            "parameters",
            "parameter_options",
            "validation_errors",
            "consent_required",
            "consent_requested",
            "consent_granted",
            "consent_senator",
        ]
