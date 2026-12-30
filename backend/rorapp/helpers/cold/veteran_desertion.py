from rorapp.helpers.hot.force_strength import force_strength
from rorapp.helpers.cold.unit_lists import unit_list_to_string
from rorapp.models import Campaign, Legion, Log, War


def desert_to_primary_rebel(game_id: int) -> None:
    revolt = War.objects.select_related("primary_rebel").get(
        game=game_id, primary_rebel__isnull=False, status=War.Status.ACTIVE
    )
    rebel = revolt.primary_rebel
    assert rebel is not None
    rebel_army = Campaign.objects.get(war=revolt, commander=rebel, dissolved=False)

    deserters = list(
        Legion.objects.filter(
            game=game_id, veteran=True, allegiance__rebel=True, destroyed=False
        )
        .exclude(campaign=rebel_army)
        .order_by("number")
    )
    if not deserters:
        return

    deserted_campaign_ids = {l.campaign_id for l in deserters if l.campaign_id}
    for legion in deserters:
        legion.campaign = rebel_army
    Legion.objects.bulk_update(deserters, ["campaign"])
    Campaign.objects.filter(id__in=deserted_campaign_ids, commander__isnull=True).exclude(
        legions__destroyed=False
    ).exclude(fleets__destroyed=False).update(dissolved=True)

    revolt.land_strength = force_strength(
        sum(l.strength for l in rebel_army.legions.all()), rebel.military
    )
    revolt.save()
    Log.create_object(
        game_id,
        f"{unit_list_to_string(deserters, [])} deserted to {rebel.display_name}.",
    )
