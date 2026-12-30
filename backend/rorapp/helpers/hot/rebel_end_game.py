from typing import List

from rorapp.game_state.game_state_snapshot import GameStateSnapshot
from rorapp.helpers.hot.campaign_properties import is_rebel_army
from rorapp.models import War


def attackable_wars(game_state: GameStateSnapshot) -> List[War]:
    army = next((c for c in game_state.campaigns if is_rebel_army(c)), None)
    if not army or not any(l.campaign_id == army.id for l in game_state.legions):
        return []
    fleet_count = sum(f.campaign_id == army.id for f in game_state.fleets)
    return sorted(
        (
            w
            for w in game_state.wars
            if w.status == War.Status.ACTIVE
            and not w.primary_rebel_id
            and w.has_required_fleets(fleet_count)
        ),
        key=lambda w: w.id,
    )
