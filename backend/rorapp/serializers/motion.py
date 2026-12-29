from rest_framework import serializers

from rorapp.models.motion import Motion


class MotionSerializer(serializers.ModelSerializer):
    class Meta:
        model = Motion
        fields = [
            "id",
            "game",
            "turn",
            "status",
            "owner",
            "proposed_via_tribune",
            "senator_votes",
            "votes_yea",
            "votes_nay",
            "vote_modifiers",
            "faction_voting_states",
            "senator_roles",
            "available_measure_types",
        ]
        read_only_fields = ["vote_modifiers"]
