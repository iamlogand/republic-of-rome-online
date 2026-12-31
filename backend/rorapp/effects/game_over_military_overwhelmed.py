from django.utils.timezone import now
from rorapp.classes.random_resolver import RandomResolver
from rorapp.effects.meta.base import EffectBase, EffectResult
from rorapp.game_state.game_state_snapshot import GameStateSnapshot
from rorapp.effects.helpers.hot.revolt import rebel_unopposed
from rorapp.models import Game, Log, War


class GameOverMilitaryOverwhelmedEffect(EffectBase):
    PRIORITY = 0

    @classmethod
    def validate(cls, game_state: GameStateSnapshot) -> bool:
        return (
            game_state.game.phase == Game.Phase.COMBAT
            and game_state.game.sub_phase == Game.SubPhase.END
            and len([w for w in game_state.wars if w.status == War.Status.ACTIVE]) > 3
            and not rebel_unopposed(game_state)
        )

    @classmethod
    def execute(
        cls, game_id: int, snapshot: GameStateSnapshot, random_resolver: RandomResolver
    ) -> EffectResult:

        game = Game.objects.get(id=game_id)
        game.finished_on = now()
        game.save()

        active_war_count = game.wars.filter(status=War.Status.ACTIVE).count()

        Log.create_object(
            game.id,
            f"Game over! The military was overwhelmed by {active_war_count} simultaneous wars, leading to the sack of Rome and the collapse of the Republic.",
        )

        return EffectResult()
