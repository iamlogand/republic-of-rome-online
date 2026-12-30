from typing import List, Optional

from rorapp.game_state.game_state_snapshot import GameStateSnapshot
from rorapp.helpers.hot.campaign_properties import is_rebel_army
from rorapp.models import Campaign, Legion, Senator


def _settled_rebel(game_state: GameStateSnapshot) -> Optional[Senator]:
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
    game_state: GameStateSnapshot, faction_id: int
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


def armies_facing_revolt(game_state: GameStateSnapshot) -> List[Campaign]:
    revolt_ids = {w.id for w in game_state.wars if w.primary_rebel_id}
    return [
        c
        for c in game_state.campaigns
        if c.war_id in revolt_ids and not is_rebel_army(c)
    ]
