from rorapp.classes.faction_status_item import FactionStatusItem
from rorapp.classes.random_resolver import RandomResolver
from rorapp.effects.meta.base import EffectBase, EffectResult
from rorapp.game_state.game_state_snapshot import GameStateSnapshot
from rorapp.helpers.cold.active_motion import get_defeated_measures
from rorapp.helpers.hot.active_motion import has_active_proposal
from rorapp.effects.helpers.cold.elect_governor import assign_governor
from rorapp.helpers.hot.governor_election import (
    governor_candidates,
    is_sole_candidate,
    remaining_candidates,
    vacant_provinces,
)
from rorapp.models import Game, Log, Province, Senator


class AutoAppointGovernorEffect(EffectBase):
    PRIORITY = 10

    @classmethod
    def validate(cls, game_state: GameStateSnapshot) -> bool:
        if not (
            game_state.game.phase == Game.Phase.SENATE
            and game_state.game.sub_phase == Game.SubPhase.GOVERNOR_ELECTIONS
            and not has_active_proposal(game_state.motions)
            and not any(
                f.has_status_item(FactionStatusItem.CALLED_TO_VOTE)
                for f in game_state.factions
            )
        ):
            return False
        vacant = vacant_provinces(game_state.provinces)
        candidates = governor_candidates(game_state.senators)
        return any(
            is_sole_candidate(
                province, vacant, candidates, game_state.defeated_measures
            )
            for province in vacant
        )

    @classmethod
    def execute(
        cls, game_id: int, snapshot: GameStateSnapshot, random_resolver: RandomResolver
    ) -> EffectResult:
        game = Game.objects.get(id=game_id)
        vacant = vacant_provinces(list(Province.objects.filter(game_id=game_id)))
        candidates = governor_candidates(
            list(Senator.objects.filter(game_id=game_id, alive=True))
        )

        province = next(
            province
            for province in vacant
            if is_sole_candidate(province, vacant, candidates, get_defeated_measures(game))
        )
        senator = remaining_candidates(province, candidates, get_defeated_measures(game))[0]
        assign_governor(province, senator)
        Log.create_object(
            game_id,
            f"{senator.display_name} was the only remaining candidate, "
            f"so he was appointed governor of {province.name} and left Rome.",
        )
        return EffectResult()
