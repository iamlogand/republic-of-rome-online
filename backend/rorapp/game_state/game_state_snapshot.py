from typing import List, Optional

from rorapp.models import (
    AvailableAction,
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


class GameStateSnapshot:
    def __init__(self, game_id: int):
        self.available_actions: List[AvailableAction] = list(
            AvailableAction.objects.filter(game=game_id)
        )
        self.campaigns: List[Campaign] = list(
            Campaign.objects.filter(game=game_id, dissolved=False).select_related("commander", "war")
        )
        self.enemy_leaders: List[EnemyLeader] = list(
            EnemyLeader.objects.filter(game=game_id, dead=False)
        )
        self.factions: List[Faction] = list(Faction.objects.filter(game=game_id).order_by("position"))
        self.fleets: List[Fleet] = list(Fleet.objects.filter(game=game_id, destroyed=False))
        self.game: Game = Game.objects.get(id=game_id)
        self.legions: List[Legion] = list(Legion.objects.filter(game=game_id, destroyed=False))
        self.provinces: List[Province] = list(Province.objects.filter(game=game_id))
        self.senators: List[Senator] = list(Senator.objects.filter(game=game_id))
        self.wars: List[War] = list(
            War.objects.filter(game=game_id).exclude(status=War.Status.DEFEATED)
        )

        # Pre-computed from Motion/Measure queries so is_allowed() avoids
        # extra DB hits (mirrors GameStateProjection's attributes)
        from rorapp.helpers.active_motion import (
            get_defeated_proposals,
            get_disbanded_numbers,
            is_consul_for_life_proposed,
        )

        self.defeated_proposals: List[str] = get_defeated_proposals(self.game)
        disbanded_legions, disbanded_fleets = get_disbanded_numbers(self.game)
        self.disbanded_legion_numbers: List[int] = disbanded_legions
        self.disbanded_fleet_numbers: List[int] = disbanded_fleets
        self.consul_for_life_proposed: bool = is_consul_for_life_proposed(
            self.game
        )

    def get_available_action(self, available_action_id) -> Optional[AvailableAction]:
        return next(
            (f for f in self.available_actions if f.id == available_action_id), None
        )

    def get_faction(self, faction_id) -> Optional[Faction]:
        return next((f for f in self.factions if f.id == faction_id), None)

    def get_province(self, province_id) -> Optional[Province]:
        return next((p for p in self.provinces if p.id == province_id), None)

    def get_senator(self, senator_id) -> Optional[Senator]:
        return next((f for f in self.senators if f.id == senator_id), None)
