from rorapp.classes.faction_status_item import FactionStatusItem
from rorapp.models import Faction, Motion


def clear_proposal_state(game_id: int):

    # Invalidate any VOTING motion so has_active_proposal() returns False
    Motion.objects.filter(game_id=game_id, status=Motion.Status.VOTING).update(
        status=Motion.Status.INVALIDATED
    )

    factions = list(Faction.objects.filter(game=game_id))
    for faction in factions:
        faction.remove_status_item(FactionStatusItem.PROPOSED_VIA_TRIBUNE)
    Faction.objects.bulk_update(factions, ["status_items"])
