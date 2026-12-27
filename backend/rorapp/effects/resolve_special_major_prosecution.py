from rorapp.classes.faction_status_item import FactionStatusItem
from rorapp.classes.random_resolver import RandomResolver
from rorapp.effects.meta.base import EffectBase, EffectResult
from rorapp.game_state.game_state_snapshot import GameStateSnapshot
from rorapp.helpers.cold.active_motion import get_voting_motion as get_voting_motion_cold
from rorapp.helpers.hot.active_motion import has_active_proposal
from rorapp.effects.helpers.cold.motion_result import log_motion_result
from rorapp.helpers.cold.special_major_prosecution import (
    conclude_special_major_prosecution,
    convict,
)
from rorapp.models import Game, Motion, Senator


class ResolveSpecialMajorProsecutionEffect(EffectBase):
    PRIORITY = 10

    @classmethod
    def validate(cls, game_state: GameStateSnapshot) -> bool:
        return (
            game_state.game.phase == Game.Phase.SENATE
            and game_state.game.sub_phase
            == Game.SubPhase.SPECIAL_MAJOR_PROSECUTION
            and has_active_proposal(game_state.motions)
            and all(
                f.has_status_item(FactionStatusItem.DONE) for f in game_state.factions
            )
        )

    @classmethod
    def execute(
        cls, game_id: int, snapshot: GameStateSnapshot, random_resolver: RandomResolver
    ) -> EffectResult:

        game = Game.objects.get(id=game_id)
        accused = next(
            (
                s
                for s in Senator.objects.filter(game=game_id)
                if s.has_status_item(Senator.StatusItem.ACCUSED)
            ),
            None,
        )
        if accused is None:
            return EffectResult(executed=False)

        motion = get_voting_motion_cold(game)
        guilty = motion.votes_yea > motion.votes_nay if motion else False
        log_motion_result(game, passed=guilty)

        passed_motion_ids: list[int] = []
        if motion:
            motion.status = Motion.Status.PASSED if guilty else Motion.Status.REJECTED
            motion.save(update_fields=["status"])
            if guilty:
                passed_motion_ids.append(motion.id)

        deaths = convict(game_id, accused, random_resolver) if guilty else []
        conclude_special_major_prosecution(game_id, deaths)

        return EffectResult(new_passed_motion_ids=passed_motion_ids)
