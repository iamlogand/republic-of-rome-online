from typing import Optional

from rorapp.game_state.game_state_snapshot import GameStateSnapshot
from rorapp.models import Faction, Senator


def find_presiding_magistrate_faction(
    snapshot: GameStateSnapshot,
) -> Optional[Faction]:
    for s in snapshot.senators:
        if (
            s.has_title(Senator.Title.PRESIDING_MAGISTRATE)
            and s.faction_id is not None
        ):
            return snapshot.get_faction(s.faction_id)
    return None
