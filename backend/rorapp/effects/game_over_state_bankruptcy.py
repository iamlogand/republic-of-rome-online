from django.utils.timezone import now
from rorapp.classes.random_resolver import RandomResolver
from rorapp.effects.meta.effect_base import EffectBase
from rorapp.game_state.game_state_snapshot import GameStateSnapshot
from rorapp.helpers.rebel_victory import get_primary_rebel, resolve_rebel_victory
from rorapp.models import Game, Log


class GameOverStateBankruptcyEffect(EffectBase):

    def validate(self, game_state: GameStateSnapshot) -> bool:
        return (
            not (
                game_state.game.phase == Game.Phase.REVENUE
                and game_state.game.sub_phase
                in (
                    Game.SubPhase.REDISTRIBUTION,
                    Game.SubPhase.REBEL_LEGIONS_RELEASE,
                    Game.SubPhase.RELEASED_LEGIONS_DISBANDMENT,
                )
            )
            and game_state.game.sub_phase != Game.SubPhase.REBEL_END_GAME
            and game_state.game.state_treasury < 0
        )

    def execute(self, game_id: int, random_resolver: RandomResolver) -> bool:

        game = Game.objects.get(id=game_id)
        text = "The State Treasury fell into bankruptcy. With no means to sustain her obligations, the Republic"
        rebel = get_primary_rebel(game_id)
        if rebel:
            resolve_rebel_victory(
                game, rebel, f"{text} fell to {rebel.display_name}", coup=False
            )
            return True

        game.finished_on = now()
        game.save()
        Log.create_object(game.id, f"Game over! {text} collapsed.")

        return True
