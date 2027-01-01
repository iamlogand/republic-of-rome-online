from rest_framework import serializers

from rorapp.helpers.cold.effective_loyalty import get_effective_loyalty
from rorapp.models import Senator


class SenatorSerializer(serializers.ModelSerializer):
    loyalty = serializers.SerializerMethodField()

    class Meta:
        model = Senator
        fields = [
            "id",
            "game",
            "family_name",
            "statesman_name",
            "family",
            "code",
            "faction",
            "alive",
            "rebel",
            "captor",
            "military",
            "oratory",
            "loyalty",
            "influence",
            "popularity",
            "knights",
            "talents",
            "votes",
            "ransom",
            "status_items",
            "titles",
            "concessions",
            "corrupt_concessions",
            "location",
            "display_name",
        ]

    def get_loyalty(self, senator: Senator) -> int:
        return get_effective_loyalty(senator)
