from rorapp.classes.random_resolver import RandomResolver
from rorapp.effects.meta.base import EffectBase, EffectResult
from rorapp.game_state.game_state_snapshot import GameStateSnapshot
from rorapp.helpers.hot.active_motion import (
    compute_motion_description,
    get_interrupted_motion,
    has_active_proposal,
    unsubmitted_tribune_owner_ids,
)
from rorapp.models import Game, Log, Motion


class ResumeInterruptedVoteEffect(EffectBase):
    # The vote returns before anything else can take the floor or end the phase
    PRIORITY = 5

    @classmethod
    def validate(cls, game_state: GameStateSnapshot) -> bool:
        game = game_state.game
        if game.phase != Game.Phase.SENATE or not get_interrupted_motion(
            game_state.motions
        ):
            return False
        # The tribune's own proposal may have sent the presiding magistrate to war
        if game.sub_phase == Game.SubPhase.END:
            return True
        return (
            game.sub_phase == Game.SubPhase.OTHER_BUSINESS
            and not has_active_proposal(game_state.motions)
            and not unsubmitted_tribune_owner_ids(game_state.motions)
        )

    @classmethod
    def execute(
        cls, game_id: int, snapshot: GameStateSnapshot, random_resolver: RandomResolver
    ) -> EffectResult:
        from rorapp.engine.measure_pipeline import is_motion_valid

        motion = get_interrupted_motion(snapshot.motions)
        assert motion is not None
        if snapshot.game.sub_phase != Game.SubPhase.END and is_motion_valid(motion):
            motion.status = Motion.Status.VOTING
            description = compute_motion_description(motion)
            message = f"The vote resumed on the motion: {description}."
        else:
            motion.status = Motion.Status.INVALIDATED
            message = "The suspended motion automatically failed, as it was no longer valid."
        motion.save(update_fields=["status"])
        Log.create_object(game_id, message)
        return EffectResult()
