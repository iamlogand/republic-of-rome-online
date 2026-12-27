from django.utils.timezone import now
from rorapp.classes.random_resolver import RandomResolver
from rorapp.effects.meta.effect_base import EffectBase
from rorapp.game_state.game_state_snapshot import GameStateSnapshot
from rorapp.helpers.rebel_victory import describe_rebel_outcome, get_primary_rebel
from rorapp.helpers.revolt import rebel_unopposed
from rorapp.helpers.text import possessive
from rorapp.models import Game, Log


class GameOverRebelEffect(EffectBase):

    # A rebel who defeats the Senate, or whom it fails to attack, has won (1.12.2)
    def validate(self, game_state: GameStateSnapshot) -> bool:
        return game_state.game.rebel_defeated_senate or rebel_unopposed(game_state)

    def execute(self, game_id: int, random_resolver: RandomResolver) -> bool:
        game = Game.objects.get(id=game_id)
        rebel = get_primary_rebel(game_id)
        if rebel is None:
            return False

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

        return True
