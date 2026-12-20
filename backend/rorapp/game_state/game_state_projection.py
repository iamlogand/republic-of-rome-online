import copy
from typing import List

from rorapp.game_state.game_state_snapshot import GameStateSnapshot
from rorapp.models import (
    Campaign,
    EnemyLeader,
    Faction,
    Fleet,
    Game,
    Legion,
    Province,
    Senator,
    War,
)


class GameStateProjection:
    """A mutable, in-memory copy of game state for simulating measure effects."""

    def __init__(self, snapshot: GameStateSnapshot):
        self.campaigns: List[Campaign] = [copy.deepcopy(c) for c in snapshot.campaigns]
        self.enemy_leaders: List[EnemyLeader] = [copy.deepcopy(e) for e in snapshot.enemy_leaders]
        self.factions: List[Faction] = [copy.deepcopy(f) for f in snapshot.factions]
        self.fleets: List[Fleet] = [copy.deepcopy(f) for f in snapshot.fleets]
        self.game: Game = copy.deepcopy(snapshot.game)
        self.legions: List[Legion] = [copy.deepcopy(l) for l in snapshot.legions]
        self.provinces: List[Province] = [copy.deepcopy(p) for p in snapshot.provinces]
        self.senators: List[Senator] = [copy.deepcopy(s) for s in snapshot.senators]
        self.wars: List[War] = [copy.deepcopy(w) for w in snapshot.wars]
        self.log_messages: List[str] = []
        self._next_id = -1

        # Pre-computed from Motion/Measure queries (not derivable in-memory)
        from rorapp.helpers.active_motion import (
            get_defeated_proposals,
            get_disbanded_numbers,
            is_consul_for_life_proposed,
        )

        self.defeated_proposals: List[str] = get_defeated_proposals(snapshot.game)
        disbanded_legions, disbanded_fleets = get_disbanded_numbers(snapshot.game)
        self.disbanded_legion_numbers: List[int] = disbanded_legions
        self.disbanded_fleet_numbers: List[int] = disbanded_fleets
        self.consul_for_life_proposed: bool = is_consul_for_life_proposed(
            snapshot.game
        )

    def has_defeated_proposal(self, description: str) -> bool:
        return description in self.defeated_proposals

    def next_id(self) -> int:
        """Get a placeholder ID for objects not yet in the database."""
        placeholder = self._next_id
        self._next_id -= 1
        return placeholder
