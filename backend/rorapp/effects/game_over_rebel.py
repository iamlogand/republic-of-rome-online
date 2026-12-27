from rorapp.classes.random_resolver import RandomResolver
from rorapp.effects.meta.effect_base import EffectBase
from rorapp.game_state.game_state_snapshot import GameStateSnapshot
from rorapp.helpers.rebel_victory import get_primary_rebel, resolve_rebel_victory
from rorapp.helpers.revolt import rebel_unopposed
from rorapp.helpers.text import possessive
from rorapp.models import Game


class GameOverRebelEffect(EffectBase):

    # A rebel who defeats the Senate, or whom it fails to attack, has won (1.12.2)
    def validate(self, game_state: GameStateSnapshot) -> bool:
        return game_state.game.rebel_defeated_senate or rebel_unopposed(game_state)

    def execute(self, game_id: int, random_resolver: RandomResolver) -> bool:
        game = Game.objects.get(id=game_id)
        rebel = get_primary_rebel(game_id)
        if rebel is None:
            return False

        account = possessive(rebel.display_name) + (
            " coup succeeded"
            if game.rebel_defeated_senate
            else " march on Rome went unopposed"
        )
        resolve_rebel_victory(game, rebel, account, coup=True)
        return True
