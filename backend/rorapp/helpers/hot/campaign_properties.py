from typing import TYPE_CHECKING

from rorapp.models.war import War

if TYPE_CHECKING:
    from rorapp.models.campaign import Campaign


def is_land_victory(campaign: "Campaign") -> bool:
    return campaign.war.status == War.Status.DEFEATED


def is_rebel_army(campaign: "Campaign") -> bool:
    """The army of a Senator in revolt, which the Senate cannot command (1.11.3)."""
    return bool(campaign.commander and campaign.commander.rebel)


def get_campaign_display_name(campaign: "Campaign") -> str:
    if campaign.commander:
        commander_name = campaign.commander.display_name
        return (
            commander_name
            + ("'" if commander_name.endswith("s") else "'s")
            + " Campaign"
        )
    else:
        return "uncommanded Campaign"
