from rorapp.classes.random_resolver import RandomResolver
from rorapp.effects.meta.base import EffectBase, EffectResult
from rorapp.game_state.game_state_snapshot import GameStateSnapshot
from rorapp.helpers.hot.active_motion import get_pending_motion, has_active_motion
from rorapp.helpers.hot.presiding_magistrate import find_presiding_magistrate_faction
from rorapp.models import Game, Motion, Senator

_MOTION_SUB_PHASES = {
    Game.SubPhase.CONSULAR_ELECTION,
    Game.SubPhase.CENSOR_ELECTION,
    Game.SubPhase.DICTATOR_ELECTION,
    Game.SubPhase.GOVERNOR_ELECTIONS,
    Game.SubPhase.PROSECUTION,
    Game.SubPhase.OTHER_BUSINESS,
}


class CreateMotionEffect(EffectBase):
    PRIORITY = 10

    @classmethod
    def validate(cls, game_state: GameStateSnapshot) -> bool:
        if game_state.game.phase != Game.Phase.SENATE:
            return False
        if game_state.game.sub_phase not in _MOTION_SUB_PHASES:
            return False
        if has_active_motion(game_state.motions):
            return False

        # Don't create a motion while an election result is pending installation
        if any(
            s.has_status_item(Senator.StatusItem.INCOMING_CONSUL)
            or s.has_status_item(Senator.StatusItem.INCOMING_CENSOR)
            for s in game_state.senators
        ):
            return False

        return (
            cls._can_promote(game_state)
            or find_presiding_magistrate_faction(game_state) is not None
        )

    @staticmethod
    def _can_promote(snapshot: GameStateSnapshot) -> bool:
        # The Censor needs a separate draft while a tribune waits through prosecutions.
        return (
            snapshot.game.sub_phase != Game.SubPhase.PROSECUTION
            and get_pending_motion(snapshot.motions) is not None
        )

    @classmethod
    def execute(
        cls, game_id: int, snapshot: GameStateSnapshot, random_resolver: RandomResolver
    ) -> EffectResult:
        if cls._can_promote(snapshot):
            motion = get_pending_motion(snapshot.motions)
            assert motion is not None
            motion.status = Motion.Status.BUILDING
            motion.save(update_fields=["status"])
        else:
            pm = find_presiding_magistrate_faction(snapshot)
            assert pm is not None
            motion = Motion.objects.create(
                game_id=game_id,
                status=Motion.Status.BUILDING,
                owner=pm,
                turn=snapshot.game.turn,
            )

        return EffectResult(new_building_motion_ids=[motion.id])
