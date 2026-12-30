from rorapp.classes.random_resolver import RandomResolver
from rorapp.effects.helpers.cold.motion_result import log_motion_result
from rorapp.effects.meta.base import EffectBase, EffectResult
from rorapp.game_state.game_state_snapshot import GameStateSnapshot
from rorapp.helpers.cold.active_motion import (
    get_voting_motion as get_voting_motion_cold,
)
from rorapp.helpers.cold.special_major_prosecution import (
    conclude_special_major_prosecution,
    convict,
)
from rorapp.helpers.hot.active_motion import (
    all_factions_done_voting,
    get_senator_with_role,
)
from rorapp.models import Game, Motion


class ResolveSpecialMajorProsecutionEffect(EffectBase):
    PRIORITY = 10

    @classmethod
    def validate(cls, game_state: GameStateSnapshot) -> bool:
        return (
            game_state.game.phase == Game.Phase.SENATE
            and game_state.game.sub_phase == Game.SubPhase.SPECIAL_MAJOR_PROSECUTION
            and get_senator_with_role(
                game_state.senators, game_state.motions, Motion.SenatorRole.ACCUSED
            )
            is not None
            and all_factions_done_voting(game_state.motions, game_state.factions)
        )

    @classmethod
    def execute(
        cls, game_id: int, snapshot: GameStateSnapshot, random_resolver: RandomResolver
    ) -> EffectResult:

        game = Game.objects.get(id=game_id)
        accused = get_senator_with_role(
            snapshot.senators, snapshot.motions, Motion.SenatorRole.ACCUSED
        )
        if accused is None:
            return EffectResult(executed=False)

        motion = get_voting_motion_cold(game)
        if motion is None:
            return EffectResult(executed=False)
        guilty = motion.votes_yea > motion.votes_nay
        log_motion_result(game, passed=guilty)

        motion.status = Motion.Status.PASSED if guilty else Motion.Status.REJECTED
        motion.save(update_fields=["status"])

        deaths = convict(game_id, accused, random_resolver) if guilty else []
        conclude_special_major_prosecution(game_id, deaths)

        # Conviction already resolved the trial. The accused may now be dead.
        return EffectResult()
