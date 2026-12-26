from typing import Optional

from rorapp.classes.faction_status_item import FactionStatusItem
from rorapp.helpers.cold.active_motion import get_current_description
from rorapp.models import Faction, Game, Log, Senator


def get_presiding_magistrate(senators) -> Optional[Senator]:
    """Return the senator holding the Presiding Magistrate title, or None."""
    return next(
        (s for s in senators if s.has_title(Senator.Title.PRESIDING_MAGISTRATE)),
        None,
    )


def log_proposal(game_id: int, faction: Faction, game: Game, note: str = "") -> None:
    description = get_current_description(game) or ""
    is_tribune_proposal = faction.has_status_item(FactionStatusItem.PLAYED_TRIBUNE)
    if is_tribune_proposal:
        faction.remove_status_item(FactionStatusItem.PLAYED_TRIBUNE)
        faction.add_status_item(FactionStatusItem.PROPOSED_VIA_TRIBUNE)
        Log.create_object(
            game_id,
            f"{faction.display_name} used their tribune to propose the motion: {description}.{note}",
        )
    else:
        presiding_magistrate = [
            s
            for s in faction.senators.all()
            if s.has_title(Senator.Title.PRESIDING_MAGISTRATE)
        ][0]
        Log.create_object(
            game_id,
            f"{presiding_magistrate.display_name} proposed the motion: {description}.{note}",
        )
    faction.save()
