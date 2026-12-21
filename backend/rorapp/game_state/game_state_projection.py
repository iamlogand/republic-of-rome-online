import copy
from typing import Any, List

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


def _field_snapshot(obj: object) -> dict:
    """Capture a model instance's concrete field values for dirty-checking."""
    return {
        f.attname: copy.deepcopy(getattr(obj, f.attname))
        for f in type(obj)._meta.concrete_fields  # type: ignore[attr-defined]
    }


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

        # Snapshot initial field values for dirty-checking in persist_projection
        self._initial_state: dict[int, dict] = {}
        all_lists: list[list[Any]] = [
            self.campaigns, self.enemy_leaders, self.factions, self.fleets,
            self.legions, self.provinces, self.senators, self.wars,
        ]
        for obj_list in all_lists:
            for obj in obj_list:
                if obj.id is not None and obj.id > 0:
                    self._initial_state[obj.id] = _field_snapshot(obj)

        # Track initial IDs per list for deletion detection in persist_projection
        self._initial_ids: dict[str, set[int]] = {
            "campaigns": {c.id for c in self.campaigns},
            "enemy_leaders": {e.id for e in self.enemy_leaders},
            "factions": {f.id for f in self.factions},
            "fleets": {f.id for f in self.fleets},
            "legions": {l.id for l in self.legions},
            "provinces": {p.id for p in self.provinces},
            "senators": {s.id for s in self.senators},
            "wars": {w.id for w in self.wars},
        }
        self._initial_game_state: dict = _field_snapshot(self.game)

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
