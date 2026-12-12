from rest_framework import serializers

from rorapp.models.motion import Motion


class MotionSerializer(serializers.ModelSerializer):
    class Meta:
        model = Motion
        fields = [
            "id",
            "game",
            "status",
            "group_type",
            "owner",
            "proposed_via_tribune",
            "senator_votes",
            "faction_voting_states",
            "senator_roles",
            "available_measure_types",
        ]
