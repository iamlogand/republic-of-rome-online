from rorapp.classes.random_resolver import RandomResolver
from rorapp.effects.meta.effect_base import EffectBase
from rorapp.game_state.game_state_snapshot import GameStateSnapshot
from rorapp.measures.meta.pipeline import run_pipeline
from rorapp.models import Game, Motion, Senator


class CreateMotionEffect(EffectBase):

    def validate(self, game_state: GameStateSnapshot) -> bool:
        if game_state.game.phase != Game.Phase.SENATE:
            return False
        if game_state.game.sub_phase in (
            Game.SubPhase.START,
            Game.SubPhase.END,
        ):
            return False
        has_building_motion = any(
            m
            for m in Motion.objects.filter(game=game_state.game)
            if m.status == Motion.Status.BUILDING
        )
        return not has_building_motion

    def execute(self, game_id: int, random_resolver: RandomResolver) -> bool:
        senators = Senator.objects.filter(game_id=game_id)
        presiding_magistrate = next(
            (s for s in senators if s.has_title(Senator.Title.PRESIDING_MAGISTRATE)),
            None,
        )
        if not presiding_magistrate:
            return False

        motion = Motion.objects.create(
            game_id=game_id,
            status=Motion.Status.BUILDING,
            owner_id=presiding_magistrate.faction_id,
        )

        run_pipeline(motion)
        return True
