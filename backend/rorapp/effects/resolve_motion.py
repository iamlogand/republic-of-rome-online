from rorapp.classes.faction_status_item import FactionStatusItem
from rorapp.classes.random_resolver import RandomResolver
from rorapp.effects.meta.effect_base import EffectBase
from rorapp.game_state.game_state_snapshot import GameStateSnapshot
from rorapp.helpers.clear_proposal_state import clear_proposal_state
from rorapp.helpers.motion_result import log_motion_result
from rorapp.helpers.unanimous_defeat import handle_unanimous_defeat
from rorapp.measures.meta.pipeline import execute_motion
from rorapp.measures.meta.registry import measure_registry
from rorapp.models import Game, Motion

_ELECTION_SUB_PHASES = {
    Game.SubPhase.CONSULAR_ELECTION,
    Game.SubPhase.CENSOR_ELECTION,
    Game.SubPhase.DICTATOR_ELECTION,
    Game.SubPhase.GOVERNOR_ELECTIONS,
}


class ResolveMotionEffect(EffectBase):

    def validate(self, game_state: GameStateSnapshot) -> bool:
        return (
            game_state.game.phase == Game.Phase.SENATE
            and not (
                game_state.game.current_proposal is None
                or game_state.game.current_proposal == ""
            )
            and all(
                f.has_status_item(FactionStatusItem.DONE) for f in game_state.factions
            )
            and Motion.objects.filter(
                game=game_state.game, status=Motion.Status.VOTING
            ).exists()
        )

    def execute(self, game_id: int, random_resolver: RandomResolver) -> bool:
        game = Game.objects.get(id=game_id)
        motion = Motion.objects.filter(
            game=game, status=Motion.Status.VOTING
        ).first()
        if not motion:
            return False

        if game.votes_yea > game.votes_nay:
            # Motion passed
            log_motion_result(game, passed=True)
            execute_motion(motion)
            motion.status = Motion.Status.PASSED

            if game.sub_phase in _ELECTION_SUB_PHASES:
                game.clear_senate_sub_phase_proposals()
        else:
            # Motion rejected
            measures = list(motion.measures.order_by("position"))
            for measure in measures:
                measure_cls = measure_registry.get(measure.type)
                if measure_cls:
                    description = measure_cls.get_description(
                        game_id, measure.parameters
                    )
                    if description:
                        game.add_defeated_proposal(description)

            log_motion_result(game, passed=False)
            handle_unanimous_defeat(game_id)
            motion.status = Motion.Status.REJECTED

        motion.save(update_fields=["status"])
        game.save()
        clear_proposal_state(game_id)
        return True
