from functools import cached_property
from typing import List

from rorapp.game_state.game_state_base import GameStateBase
from django.db.models import Prefetch

from rorapp.helpers.hot.active_motion import (
    get_defeated_measures as _get_defeated_measures,
    get_disbanded_numbers as _get_disbanded_numbers,
    is_consul_for_life_proposed as _is_consul_for_life_proposed,
)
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


class GameStateSnapshot(GameStateBase):
    def __init__(self, game_id: int):
        self.game: Game = Game.objects.get(id=game_id)
        self.campaigns: List[Campaign] = list(
            Campaign.objects.filter(game=game_id, dissolved=False).select_related(
                "commander", "war"
            )
        )
        self.enemy_leaders: List[EnemyLeader] = list(
            EnemyLeader.objects.filter(game=game_id, dead=False)
        )
        self.factions: List[Faction] = list(
            Faction.objects.filter(game=game_id).order_by("position")
        )
        self.motions: List[Motion] = list(
            Motion.objects.filter(game=game_id, turn=self.game.turn).prefetch_related(
                Prefetch("measures", queryset=Measure.objects.order_by("position"))
            )
        )
        self.provinces: List[Province] = list(
            Province.objects.filter(game=game_id).select_related("governor")
        )
        self.senators: List[Senator] = list(
            Senator.objects.filter(game=game_id).select_related("faction")
        )
        self.wars: List[War] = list(
            War.objects.filter(game=game_id).exclude(status=War.Status.DEFEATED)
        )

        # Load all legions/fleets (including destroyed) so the hot
        # get_disbanded_numbers helper can map IDs back to numbers.
        all_legions = list(Legion.objects.filter(game=game_id))
        all_fleets = list(Fleet.objects.filter(game=game_id))
        self.legions: List[Legion] = [l for l in all_legions if not l.destroyed]
        self.fleets: List[Fleet] = [f for f in all_fleets if not f.destroyed]

        # Derived from prefetched motions — no extra DB queries.
        self.defeated_measures: List[Measure] = _get_defeated_measures(self.motions)
        self.consul_for_life_proposed: bool = _is_consul_for_life_proposed(self.motions)
        disbanded_legions, disbanded_fleets = _get_disbanded_numbers(
            self.motions, all_legions, all_fleets, self.game.phase
        )
        self.disbanded_legion_numbers: List[int] = disbanded_legions
        self.disbanded_fleet_numbers: List[int] = disbanded_fleets

    @cached_property
    def consent_requirements(self) -> dict[int, tuple[int, ...]]:
        from rorapp.helpers.hot.consent import draft_requirements

        return draft_requirements(self)

    def outstanding_consents(self, measure: Measure) -> list[int]:
        return measure.outstanding_consents(self.consent_requirements[measure.id])
