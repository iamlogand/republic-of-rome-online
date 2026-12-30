from abc import ABC
from typing import List, Optional

from rorapp.models import (
    Campaign,
    EnemyLeader,
    Faction,
    Fleet,
    Game,
    Legion,
    Measure,
    Motion,
    Province,
    Senator,
    War,
)


class GameStateBase(ABC):
    """Common read interface for all game state representations.

    Subclasses must populate every collection attribute (either in __init__
    or as a @property).  The concrete getter methods work by scanning those
    collections, so they are free for all subclasses.
    """

    campaigns: List[Campaign]
    enemy_leaders: List[EnemyLeader]
    factions: List[Faction]
    fleets: List[Fleet]
    game: Game
    legions: List[Legion]
    motions: List[Motion]
    provinces: List[Province]
    senators: List[Senator]
    wars: List[War]

    defeated_measures: List[Measure]
    disbanded_legion_numbers: List[int]
    disbanded_fleet_numbers: List[int]
    consul_for_life_proposed: bool

    def get_campaign(self, campaign_id) -> Optional[Campaign]:
        return next((c for c in self.campaigns if c.id == campaign_id), None)

    def get_enemy_leader(self, enemy_leader_id) -> Optional[EnemyLeader]:
        return next((e for e in self.enemy_leaders if e.id == enemy_leader_id), None)

    def get_faction(self, faction_id) -> Optional[Faction]:
        return next((f for f in self.factions if f.id == faction_id), None)

    def get_fleet(self, fleet_id) -> Optional[Fleet]:
        return next((f for f in self.fleets if f.id == fleet_id), None)

    def get_legion(self, legion_id) -> Optional[Legion]:
        return next((l for l in self.legions if l.id == legion_id), None)

    def get_province(self, province_id) -> Optional[Province]:
        return next((p for p in self.provinces if p.id == province_id), None)

    def get_senator(self, senator_id) -> Optional[Senator]:
        return next((s for s in self.senators if s.id == senator_id), None)

    def get_war(self, war_id) -> Optional[War]:
        return next((w for w in self.wars if w.id == war_id), None)
