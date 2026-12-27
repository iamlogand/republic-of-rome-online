from rorapp.classes.faction_status_item import FactionStatusItem
from rorapp.classes.random_resolver import RandomResolver
from rorapp.effects.meta.base import EffectBase, EffectResult
from rorapp.game_state.game_state_snapshot import GameStateSnapshot
from rorapp.helpers.cold.clear_proposal_state import clear_proposal_state
from rorapp.effects.helpers.cold.motion_result import log_motion_result
from rorapp.effects.helpers.cold.unanimous_defeat import handle_unanimous_defeat
from rorapp.helpers.hot.active_motion import has_active_proposal
from rorapp.models import Game, Motion


class ResolveMotionEffect(EffectBase):
    PRIORITY = 10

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
            and has_active_proposal(game_state.motions)
        )

    @classmethod
    def execute(
        cls, game_id: int, snapshot: GameStateSnapshot, random_resolver: RandomResolver
    ) -> EffectResult:
        game = Game.objects.get(id=game_id)
        motion = Motion.objects.filter(
            game=game, status=Motion.Status.VOTING
        ).first()
        if not motion:
            return EffectResult(executed=False)

        if motion.votes_yea > motion.votes_nay:
            # Motion passed
            log_motion_result(game, passed=True)
            motion.status = Motion.Status.PASSED
            motion.save(update_fields=["status"])
            clear_proposal_state(game_id)
            return EffectResult(new_passed_motion_ids=[motion.id])

        else:
            # Motion rejected
            log_motion_result(game, passed=False)
            handle_unanimous_defeat(game_id)
            motion.status = Motion.Status.REJECTED
            motion.save(update_fields=["status"])
            clear_proposal_state(game_id)
            return EffectResult()
