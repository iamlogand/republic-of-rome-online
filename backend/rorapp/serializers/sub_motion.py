from rest_framework import serializers

from rorapp.models.sub_motion import SubMotion


class SubMotionSerializer(serializers.ModelSerializer):
    class Meta:
        model = SubMotion
        fields = [
            "id",
            "motion",
            "type",
            "position",
            "parameters",
        ]
