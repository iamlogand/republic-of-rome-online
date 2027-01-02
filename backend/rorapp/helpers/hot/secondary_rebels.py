from typing import List

from rorapp.game_state.game_state_snapshot import GameStateSnapshot
from rorapp.models import Senator


def secondary_rebel_candidates(game_state: GameStateSnapshot) -> List[Senator]:
    primary_rebel = next(
        (
            s
            for s in game_state.senators
            if s.has_status_item(Senator.StatusItem.DECLARED_REVOLT)
        ),
        None,
    )
    if not primary_rebel:
        return []
    governor_ids = {p.governor_id for p in game_state.provinces}
    return [
        s
        for s in sorted(game_state.senators, key=lambda senator: senator.family_name)
        if s.faction_id == primary_rebel.faction_id
        and s.alive
        and not s.rebel
        and not s.captive
        and (
            not s.has_title(Senator.Title.MASTER_OF_HORSE)
            or primary_rebel.has_title(Senator.Title.DICTATOR)
        )
        and s.id not in governor_ids
    ]
