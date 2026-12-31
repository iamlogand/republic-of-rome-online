from collections import Counter
from typing import Sequence

from django.db.models import Count, Q

from rorapp.classes.faction_status_item import FactionStatusItem
from rorapp.helpers.hot.campaign_properties import get_campaign_display_name
from rorapp.helpers.hot.text import to_sentence_case
from rorapp.helpers.cold.unit_lists import unit_list_to_string
from rorapp.models import Campaign, Faction, Fleet, Game, Log


def clear_storm_at_sea_decision(game: Game) -> None:
    factions = list(Faction.objects.filter(game=game))
    for faction in factions:
        faction.remove_status_item(FactionStatusItem.AWAITING_DECISION)
    Faction.objects.bulk_update(factions, ["status_items"])

    game.storm_at_sea_fleet_losses = 0
    game.save(update_fields=["storm_at_sea_fleet_losses"])


def destroy_storm_fleets(game: Game, fleets: Sequence[Fleet]) -> None:
    """Destroy selected Roman fleets and log any newly unsupported campaigns."""
    selected_fleets = sorted(fleets, key=lambda fleet: fleet.number)
    selected_by_campaign = Counter(
        fleet.campaign_id for fleet in selected_fleets if fleet.campaign_id is not None
    )

    campaigns = list(
        Campaign.objects.filter(game=game, id__in=selected_by_campaign)
        .annotate(
            fleet_count=Count(
                "fleets", filter=Q(fleets__destroyed=False), distinct=True
            ),
            legion_count=Count(
                "legions", filter=Q(legions__destroyed=False), distinct=True
            ),
        )
        .select_related("commander", "war")
    )
    newly_unsupported = []
    for campaign in campaigns:
        if campaign.commander is None:
            continue
        if campaign.war.naval_strength == 0 and campaign.legion_count == 0:
            continue

        fleet_count_after = campaign.fleet_count - selected_by_campaign[campaign.id]
        was_supported = campaign.war.has_required_fleets(campaign.fleet_count)
        is_supported = campaign.war.has_required_fleets(fleet_count_after)
        if was_supported and not is_supported:
            newly_unsupported.append(campaign)

    Fleet.objects.filter(
        game=game, id__in=[fleet.id for fleet in selected_fleets]
    ).update(destroyed=True)
    Log.create_object(
        game.id,
        f"Storm at Sea destroyed {unit_list_to_string([], selected_fleets)}.",
    )

    for campaign in sorted(newly_unsupported, key=lambda item: item.id):
        campaign_name = to_sentence_case(get_campaign_display_name(campaign))
        if campaign.war.naval_strength == 0:
            Log.create_object(
                game.id,
                f"{campaign_name} no longer has sufficient Fleet support for its land battle against the {campaign.war.name}. Unless sufficient Fleet support is restored during the Senate Phase, it will be automatically recalled.",
            )
        else:
            Log.create_object(
                game.id,
                f"{campaign_name} no longer has any Fleets for its naval battle against the {campaign.war.name}. Unless at least one Fleet is assigned during the Senate Phase, it will be automatically recalled.",
            )
