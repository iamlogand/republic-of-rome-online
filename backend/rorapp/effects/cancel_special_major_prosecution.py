from rorapp.classes.random_resolver import RandomResolver
from rorapp.effects.meta.base import EffectBase, EffectResult
from rorapp.game_state.game_state_snapshot import GameStateSnapshot
from rorapp.helpers.cold.special_major_prosecution import (
    conclude_special_major_prosecution,
    log_prosecution_cancelled,
)
from rorapp.models import Game, Senator


class CancelSpecialMajorProsecutionEffect(EffectBase):
    PRIORITY = 10

    @classmethod
    def validate(cls, game_state: GameStateSnapshot) -> bool:
        # An assassination may be attempted during a trial (1.09.7), so the
        # accused can be killed before the senate reaches a verdict
        return (
            game_state.game.phase == Game.Phase.SENATE
            and game_state.game.sub_phase
            == Game.SubPhase.SPECIAL_MAJOR_PROSECUTION
            and bool(game_state.game.special_major_prosecutions)
            and not any(
                s.has_status_item(Senator.StatusItem.ACCUSED)
                for s in game_state.senators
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
