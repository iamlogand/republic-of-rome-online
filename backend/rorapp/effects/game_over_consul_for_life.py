from django.utils.timezone import now

from rorapp.classes.random_resolver import RandomResolver
from rorapp.effects.meta.base import EffectBase, EffectResult
from rorapp.game_state.game_state_snapshot import GameStateSnapshot
from rorapp.helpers.hot.campaign_properties import is_land_victory
from rorapp.helpers.hot.consul_for_life import get_consul_for_life
from rorapp.models import Game, Log, Senator


class GameOverConsulForLifeEffect(EffectBase):
    PRIORITY = 0

    # The Consul for Life wins if he survives to the end of a Revolution Phase (1.12.2)
    @classmethod
    def validate(cls, game_state: GameStateSnapshot) -> bool:
        return (
            game_state.game.phase == Game.Phase.REVOLUTION
            and game_state.game.sub_phase == Game.SubPhase.REVOLT_DECLARATION
            and not any(is_land_victory(c) for c in game_state.campaigns)
            and get_consul_for_life(game_state.senators) is not None
        )

    @classmethod
    def execute(
        cls, game_id: int, snapshot: GameStateSnapshot, random_resolver: RandomResolver
    ) -> EffectResult:
        consul_for_life = get_consul_for_life(
            Senator.objects.filter(game=game_id, alive=True).select_related("faction")
        )
        if consul_for_life is None or not consul_for_life.faction:
            return EffectResult(executed=False)

        game = Game.objects.get(id=game_id)
        game.finished_on = now()
        game.save()

        Log.create_object(
            game_id,
            f"Game over! {consul_for_life.display_name} ruled on as Consul for Life, "
            f"so {consul_for_life.faction.display_name} wins.",
        )

        return EffectResult()
