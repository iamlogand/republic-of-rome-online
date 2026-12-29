from django.utils.timezone import now
from rorapp.classes.random_resolver import RandomResolver
from rorapp.effects.meta.base import EffectBase, EffectResult
from rorapp.game_state.game_state_snapshot import GameStateSnapshot
from rorapp.effects.helpers.hot.revolt import rebel_unopposed
from rorapp.helpers.hot.text import possessive
from rorapp.models import Game, Log, War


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
        revolt = War.objects.select_related("primary_rebel__faction").get(
            game=game_id, primary_rebel__isnull=False, status=War.Status.ACTIVE
        )
        rebel = revolt.primary_rebel
        if rebel is None or rebel.faction is None:
            return EffectResult(executed=False)

        # His revolt stops being an Active War once he has won (1.11.3)
        active_wars = (
            War.objects.filter(game=game_id, status=War.Status.ACTIVE)
            .exclude(id=revolt.id)
            .count()
        )

        game.finished_on = now()
        game.save()

        if game.rebel_defeated_senate:
            text = f"Game over! {possessive(rebel.display_name)} coup succeeded"
        else:
            text = (
                f"Game over! {possessive(rebel.display_name)} march on Rome went "
                "unopposed"
            )
        # All players lose if 4 or more Active Wars remain (1.12.3)
        if active_wars < 4:
            text += f", so {rebel.faction.display_name} wins."
        else:
            text += (
                f", but with {active_wars} ongoing wars the Republic collapsed soon "
                "after."
            )
        Log.create_object(game_id, text)

        return EffectResult()
