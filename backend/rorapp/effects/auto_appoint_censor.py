from rorapp.classes.random_resolver import RandomResolver
from rorapp.effects.meta.base import EffectBase, EffectResult
from rorapp.game_state.game_state_snapshot import GameStateSnapshot
from rorapp.helpers.cold.active_motion import get_defeated_measures
from rorapp.helpers.hot.active_motion import has_active_proposal
from rorapp.helpers.hot.censor_candidates import get_eligible_censor_candidates
from rorapp.models import Game, Measure, Senator
from rorapp.models.log import Log


class AutoAppointCensorEffect(EffectBase):
    PRIORITY = 10

    @classmethod
    def validate(cls, game_state: GameStateSnapshot) -> bool:
        if not (
            game_state.game.phase == Game.Phase.SENATE
            and game_state.game.sub_phase == Game.SubPhase.CENSOR_ELECTION
            and not has_active_proposal(game_state.motions)
        ):
            return False

        candidates, is_fallback = get_eligible_censor_candidates(game_state.senators)
        defeated_senator_ids = set()
        for measure in game_state.defeated_measures:
            if measure.type == Measure.Type.ELECT_CENSOR:
                sid = measure.parameters.get("senator")
                if sid is not None:
                    defeated_senator_ids.add(sid)
        candidates = [c for c in candidates if c.id not in defeated_senator_ids]
        # Auto-appoint only when exactly one prior consul candidate (not fallback)
        return not is_fallback and len(candidates) == 1

    @classmethod
    def execute(
        cls, game_id: int, snapshot: GameStateSnapshot, random_resolver: RandomResolver
    ) -> EffectResult:

        game = Game.objects.get(id=game_id)
        senators = list(Senator.objects.filter(game=game_id, alive=True))
        candidates, is_fallback = get_eligible_censor_candidates(senators)
        defeated_senator_ids = set()
        for measure in get_defeated_measures(game):
            if measure.type == Measure.Type.ELECT_CENSOR:
                sid = measure.parameters.get("senator")
                if sid is not None:
                    defeated_senator_ids.add(sid)
        candidates = [c for c in candidates if c.id not in defeated_senator_ids]

        if is_fallback or len(candidates) != 1:
            return EffectResult(executed=False)

        censor = candidates[0]

        # Remove PM and Censor title from whoever currently holds them
        for senator in senators:
            changed = False
            if senator.has_title(Senator.Title.PRESIDING_MAGISTRATE):
                senator.remove_title(Senator.Title.PRESIDING_MAGISTRATE)
                changed = True
            if senator.has_title(Senator.Title.CENSOR):
                senator.remove_title(Senator.Title.CENSOR)
                changed = True
            if changed:
                senator.save()

        censor.add_title(Senator.Title.CENSOR)
        censor.add_title(Senator.Title.PRESIDING_MAGISTRATE)
        censor.influence += 5
        censor.save()

        Log.create_object(
            game_id,
            f"{censor.display_name}, the only eligible candidate, was automatically appointed Censor. He gained 5 Influence.",
        )
        Log.create_object(
            game_id,
            f"{censor.display_name} took over as Presiding Magistrate to conduct prosecutions.",
        )

        game.sub_phase = Game.SubPhase.PROSECUTION
        game.prosecutions_remaining = 2
        game.save()
        return EffectResult()
