from django.contrib.auth.models import User
from rest_framework import serializers

from rorapp.helpers.cold.game_properties import (
    get_available_concessions,
    get_famine_severity,
    is_military_crisis,
)
from rorapp.serializers.helpers.cold.game_properties import (
    count_unprosecuted_wars,
    get_votes_pending,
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
    available_concessions = serializers.SerializerMethodField()
    votes_pending = serializers.SerializerMethodField()
    famine_severity = serializers.SerializerMethodField()
    unprosecuted_wars = serializers.SerializerMethodField()
    military_crisis = serializers.SerializerMethodField()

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

    def get_available_concessions(self, game):
        return get_available_concessions(game)

    def get_votes_pending(self, game):
        return get_votes_pending(game)

    def get_famine_severity(self, game):
        return get_famine_severity(game)

    def get_unprosecuted_wars(self, game):
        return count_unprosecuted_wars(game)

    def get_military_crisis(self, game):
        return is_military_crisis(game)
