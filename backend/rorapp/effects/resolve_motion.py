from rorapp.classes.faction_status_item import FactionStatusItem
from rorapp.classes.random_resolver import RandomResolver
from rorapp.effects.meta.base import EffectBase
from rorapp.game_state.game_state_snapshot import GameStateSnapshot
from rorapp.helpers.clear_proposal_state import clear_proposal_state
from rorapp.helpers.motion_result import log_motion_result
from rorapp.helpers.unanimous_defeat import handle_unanimous_defeat
from rorapp.measures.meta.manager import execute_motion
from rorapp.models import Game, Motion


class ResolveMotionEffect(EffectBase):

    # Sub-phases with their own resolve effects
    _EXCLUDED_SUB_PHASES = frozenset({
        Game.SubPhase.PROSECUTION,
        Game.SubPhase.SPECIAL_MAJOR_PROSECUTION,
    })

    @classmethod
    def validate(cls, game_state: GameStateSnapshot) -> bool:
        return (
            game_state.game.phase == Game.Phase.SENATE
            and game_state.game.sub_phase not in cls._EXCLUDED_SUB_PHASES
            and all(
                f.has_status_item(FactionStatusItem.DONE) for f in game_state.factions
            )
            and Motion.objects.filter(
                game=game_state.game, status=Motion.Status.VOTING
            ).exists()
        )

    @classmethod
    def execute(cls, game_id: int, random_resolver: RandomResolver) -> bool:
        game = Game.objects.get(id=game_id)
        motion = Motion.objects.filter(
            game=game, status=Motion.Status.VOTING
        ).first()
        if not motion:
            return False

        if motion.votes_yea > motion.votes_nay:
            # Motion passed
            log_motion_result(game, passed=True)
            execute_motion(motion)
            motion.status = Motion.Status.PASSED

        else:
            # Motion rejected
            log_motion_result(game, passed=False)
            handle_unanimous_defeat(game_id)
            motion.status = Motion.Status.REJECTED

        motion.save(update_fields=["status"])
        clear_proposal_state(game_id)
        return True
