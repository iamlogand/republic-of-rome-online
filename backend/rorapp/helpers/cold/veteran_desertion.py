from typing import List, Optional

from rorapp.game_state.game_state_live import GameStateLive
from rorapp.game_state.game_state_snapshot import GameStateSnapshot
from rorapp.helpers.cold.revolt_strength import update_revolt_strength
from rorapp.helpers.cold.unit_lists import unit_list_to_string
from rorapp.models import Campaign, Legion, Log, Senator, War


def _settled_rebel(game_state: GameStateLive | GameStateSnapshot) -> Optional[Senator]:
    rebel_ids = {w.primary_rebel_id for w in game_state.wars if w.primary_rebel_id}
    return next(
        (
            s
            for s in game_state.senators
            if s.id in rebel_ids
            and not s.has_status_item(Senator.StatusItem.DECLARED_REVOLT)
        ),
        None,
    )


def loyal_veterans_in_rebel_army(
    game_state: GameStateLive | GameStateSnapshot, faction_id: int
) -> List[Legion]:
    rebel = _settled_rebel(game_state)
    if not rebel:
        return []
    army_ids = {c.id for c in game_state.campaigns if c.commander_id == rebel.id}
    loyal_ids = {
        s.id
        for s in game_state.senators
        if s.faction_id == faction_id and s.alive and not s.rebel
    }
    return sorted(
        (
            l
            for l in game_state.legions
            if l.campaign_id in army_ids and l.allegiance_id in loyal_ids
        ),
        key=lambda l: l.number,
    )


def armies_facing_revolt(
    game_state: GameStateLive | GameStateSnapshot
) -> List[Campaign]:
    revolt_ids = {w.id for w in game_state.wars if w.primary_rebel_id}
    return [
        c for c in game_state.campaigns if c.war_id in revolt_ids and not c.rebel_army
    ]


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

    update_revolt_strength(revolt)
    Log.create_object(
        game_id,
        f"{unit_list_to_string(deserters, [])} deserted to {rebel.display_name}.",
    )
