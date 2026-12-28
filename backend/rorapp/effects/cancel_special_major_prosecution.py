from rorapp.classes.random_resolver import RandomResolver
from rorapp.effects.meta.base import EffectBase, EffectResult
from rorapp.game_state.game_state_snapshot import GameStateSnapshot
from rorapp.helpers.cold.special_major_prosecution import (
    conclude_special_major_prosecution,
    log_prosecution_cancelled,
)
from rorapp.helpers.hot.active_motion import get_senator_with_role
from rorapp.models import Game, Motion


class CancelSpecialMajorProsecutionEffect(EffectBase):
    PRIORITY = 10

    @classmethod
    def validate(cls, game_state: GameStateSnapshot) -> bool:
        # An assassination may be attempted during a trial (1.09.7), so the
        # accused can be killed before the senate reaches a verdict
        trial = game_state.game.current_prosecution
        accused = get_senator_with_role(
            game_state.senators, game_state.motions, Motion.SenatorRole.ACCUSED
        )
        return (
            game_state.game.phase == Game.Phase.SENATE
            and game_state.game.sub_phase == Game.SubPhase.SPECIAL_MAJOR_PROSECUTION
            and trial is not None
            and (
                accused is None
                or not accused.alive
                or accused.generation != trial["accused_generation"]
            )
        )

    @classmethod
    def execute(
        cls, game_id: int, snapshot: GameStateSnapshot, random_resolver: RandomResolver
    ) -> EffectResult:

        game = Game.objects.get(id=game_id)
        trial = game.current_prosecution
        if trial is None:
            return EffectResult(executed=False)

        log_prosecution_cancelled(game_id, trial["accused_name"])
        conclude_special_major_prosecution(game_id, [])

        return EffectResult()
