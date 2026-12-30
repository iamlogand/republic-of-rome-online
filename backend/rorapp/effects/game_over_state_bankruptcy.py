from django.utils.timezone import now
from rorapp.classes.random_resolver import RandomResolver
from rorapp.effects.meta.base import EffectBase, EffectResult
from rorapp.game_state.game_state_snapshot import GameStateSnapshot
from rorapp.helpers.cold.rebel_victory import get_primary_rebel, resolve_rebel_victory
from rorapp.models import Game, Log


class GameOverStateBankruptcyEffect(EffectBase):
    PRIORITY = 0

    @classmethod
    def validate(cls, game_state: GameStateSnapshot) -> bool:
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

    @classmethod
    def execute(
        cls, game_id: int, snapshot: GameStateSnapshot, random_resolver: RandomResolver
    ) -> EffectResult:

        game = Game.objects.get(id=game_id)
        text = "The State Treasury fell into bankruptcy. With no means to sustain her obligations, the Republic"
        rebel = get_primary_rebel(game_id)
        if rebel:
            resolve_rebel_victory(
                game, rebel, f"{text} fell to {rebel.display_name}", coup=False
            )
            return EffectResult()

        game.finished_on = now()
        game.save()
        Log.create_object(game.id, f"Game over! {text} collapsed.")

        return EffectResult()
