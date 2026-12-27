from rorapp.classes.random_resolver import RandomResolver
from rorapp.effects.meta.base import EffectBase, EffectResult
from rorapp.helpers.cold.game_properties import get_famine_severity
from rorapp.game_state.game_state_snapshot import GameStateSnapshot
from rorapp.helpers.hot.text import format_list
from rorapp.models import Game, Log, War


class PopulationEffect(EffectBase):
    PRIORITY = 10

    @classmethod
    def validate(cls, game_state: GameStateSnapshot) -> bool:
        return (
            game_state.game.phase == Game.Phase.POPULATION
            and game_state.game.sub_phase == Game.SubPhase.START
        )

    @classmethod
    def execute(
        cls, game_id: int, snapshot: GameStateSnapshot, random_resolver: RandomResolver
    ) -> EffectResult:

        game = Game.objects.get(id=game_id)

        # Increase unrest
        unprosecuted_war_count = War.objects.filter(
            game=game_id, unprosecuted=True
        ).count()
        famine_severity = get_famine_severity(game)
        unrest_increase = unprosecuted_war_count + famine_severity
        reasons = []
        game.unrest += unrest_increase
        
        # Build log
        if unprosecuted_war_count > 0:
            reasons.append(
                "unprosecuted wars" if unprosecuted_war_count > 1 else "an unprosecuted war"
            )
        if famine_severity > 0:
            reasons.append("famine")
        if unrest_increase > 0:
            Log.create_object(
                game_id,
                f"Unrest level increased by {unrest_increase} due to {format_list(reasons)}.",
            )

        # Progress game
        game.sub_phase = Game.SubPhase.STATE_OF_REPUBLIC_SPEECH
        game.save()
        return EffectResult()
