from rest_framework import serializers

from rorapp.helpers.hot.campaign_properties import get_campaign_display_name, is_land_victory
from rorapp.models import Campaign


class CampaignSerializer(serializers.ModelSerializer):
    land_victory = serializers.SerializerMethodField()
    display_name = serializers.SerializerMethodField()

    class Meta:
        model = Campaign
        fields = [
            "id",
            "game",
            "commander",
            "master_of_horse",
            "war",
            "land_victory",
            "display_name",
            "dissolved",
        ]

    def get_land_victory(self, campaign):
        return is_land_victory(campaign)

    def get_display_name(self, campaign):
        return get_campaign_display_name(campaign)
