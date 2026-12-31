from rorapp.classes.faction_status_item import FactionStatusItem
from rorapp.helpers.cold.senate_proposal import get_presiding_magistrate
from rorapp.helpers.cold.unanimous_defeat import do_step_down
from rorapp.models import Faction, Log, Motion, Senator


def handle_unanimous_defeat(game_id: int, motion: Motion) -> None:
    factions = list(Faction.objects.filter(game=game_id))

    if any(f.has_status_item(FactionStatusItem.PROPOSED_VIA_TRIBUNE) for f in factions):
        # No penalty for tribune-initiated proposals
        return

    senators = list(Senator.objects.filter(game=game_id))

    presiding_magistrate = get_presiding_magistrate(senators)
    if not presiding_magistrate or not presiding_magistrate.faction_id:
        return

    senators_from_other_factions = [
        s
        for s in senators
        if s.faction_id
        and s.faction_id != presiding_magistrate.faction_id
        and s.location == "Rome"
        and s.alive
    ]
    if not senators_from_other_factions:
        return

    if not all(
        motion.senator_votes.get(str(s.id), {}).get("choice")
        == Motion.VoteChoice.NAY.value
        for s in senators_from_other_factions
    ):
        return

    if presiding_magistrate.influence == 0:
        Log.create_object(
            game_id,
            f"The proposal was unanimously defeated. With no Influence left to lose, {presiding_magistrate.display_name} stepped down as Presiding Magistrate.",
        )
        do_step_down(game_id, presiding_magistrate, senators)
    else:
        Log.create_object(
            game_id,
            f"The proposal was unanimously defeated. {presiding_magistrate.display_name} must lose 1 Influence or step down.",
        )
        presiding_magistrate.add_status_item(Senator.StatusItem.UNANIMOUSLY_DEFEATED)
        presiding_magistrate.save()
