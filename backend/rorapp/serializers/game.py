from django.contrib.auth.models import User
from rest_framework import serializers

from rorapp.helpers.active_motion import (
    get_current_description,
    get_defeated_proposals,
    get_voting_motion,
)
from rorapp.models import Faction, Game


class UserSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = ["id", "username"]


class FactionSerializer(serializers.ModelSerializer):
    player = UserSerializer(read_only=True)

    class Meta:
        model = Faction
        fields = ["id", "position", "player"]


class SimpleGameSerializer(serializers.ModelSerializer):
    """Only used for API requests"""

    host = UserSerializer(read_only=True)
    factions = FactionSerializer(many=True, read_only=True)

    class Meta:
        model = Game
        fields = [
            "id",
            "name",
            "host",
            "created_on",
            "started_on",
            "finished_on",
            "factions",
            "has_password",
            "status",
        ]
        read_only_fields = [
            "created_on",
            "started_on",
            "finished_on",
            "has_password",
            "status",
        ]


class HostGameSerializer(SimpleGameSerializer):
    """Only used for API requests from the host"""

    class Meta(SimpleGameSerializer.Meta):
        fields = SimpleGameSerializer.Meta.fields + ["password"]
        read_only_fields = SimpleGameSerializer.Meta.read_only_fields


class GameSerializer(serializers.ModelSerializer):
    """Only used for WebSocket messages"""

    host = UserSerializer(read_only=True)
    current_proposal = serializers.SerializerMethodField()
    defeated_proposals = serializers.SerializerMethodField()
    votes_yea = serializers.SerializerMethodField()
    votes_nay = serializers.SerializerMethodField()

    class Meta:
        model = Game
        fields = [
            "id",
            "name",
            "host",
            "created_on",
            "started_on",
            "finished_on",
            "has_password",
            "step",
            "turn",
            "phase",
            "sub_phase",
            "state_treasury",
            "unrest",
            "current_proposal",
            "defeated_proposals",
            "votes_nay",
            "votes_yea",
            "concessions",
            "available_concessions",
            "destroyed_concessions",
            "status",
            "votes_pending",
            "deck_count",
            "famine_severity",
            "unprosecuted_wars",
            "effects",
            "era_ends",
            "military_crisis",
            "assassination_roll_result",
        ]
        read_only_fields = [
            "created_on",
            "started_on",
            "finished_on",
            "has_password",
            "step",
            "turn",
            "phase",
            "sub_phase",
            "state_treasury",
            "unrest",
            "current_proposal",
            "defeated_proposals",
            "votes_nay",
            "votes_yea",
            "concessions",
            "available_concessions",
            "destroyed_concessions",
            "status",
            "votes_pending",
            "deck_count",
            "famine_severity",
            "unprosecuted_wars",
            "effects",
            "era_ends",
            "military_crisis",
            "assassination_roll_result",
        ]

    def get_current_proposal(self, obj: Game):
        return get_current_description(obj)

    def get_defeated_proposals(self, obj: Game):
        return get_defeated_proposals(obj)

    def get_votes_yea(self, obj: Game) -> int:
        motion = get_voting_motion(obj)
        return motion.votes_yea if motion else 0

    def get_votes_nay(self, obj: Game) -> int:
        motion = get_voting_motion(obj)
        return motion.votes_nay if motion else 0
