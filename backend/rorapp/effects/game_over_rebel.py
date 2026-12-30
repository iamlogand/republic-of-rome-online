from django.utils.timezone import now
from rorapp.classes.random_resolver import RandomResolver
from rorapp.effects.meta.base import EffectBase, EffectResult
from rorapp.game_state.game_state_snapshot import GameStateSnapshot
from rorapp.effects.helpers.hot.revolt import rebel_unopposed
from rorapp.helpers.cold.rebel_victory import describe_rebel_outcome, get_primary_rebel
from rorapp.helpers.hot.text import possessive
from rorapp.models import Game, Log


class GameOverRebelEffect(EffectBase):
    PRIORITY = 0

    # A rebel who defeats the Senate, or whom it fails to attack, has won (1.12.2)
    @classmethod
    def validate(cls, game_state: GameStateSnapshot) -> bool:
        return game_state.game.rebel_defeated_senate or rebel_unopposed(game_state)

    @classmethod
    def execute(
        cls, game_id: int, snapshot: GameStateSnapshot, random_resolver: RandomResolver
    ) -> EffectResult:
        game = Game.objects.get(id=game_id)
        rebel = get_primary_rebel(game_id)
        if rebel is None:
            return EffectResult(executed=False)

        game.finished_on = now()
        game.save()

        if game.rebel_defeated_senate:
            text = f"Game over! {possessive(rebel.display_name)} coup succeeded"
        else:
            text = (
                f"Game over! {possessive(rebel.display_name)} march on Rome went "
                "unopposed"
            )
        Log.create_object(game_id, text + describe_rebel_outcome(rebel))

        return EffectResult()
