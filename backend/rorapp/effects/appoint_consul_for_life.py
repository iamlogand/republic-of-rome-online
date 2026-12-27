from rorapp.classes.random_resolver import RandomResolver
from rorapp.effects.meta.base import EffectBase, EffectResult
from rorapp.game_state.game_state_snapshot import GameStateSnapshot
from rorapp.effects.helpers.cold.consul_for_life import (
    get_consul_for_life_appointee,
    grant_consul_for_life,
)
from rorapp.models import Senator


class AppointConsulForLifeEffect(EffectBase):
    PRIORITY = 0

    @classmethod
    def validate(cls, game_state: GameStateSnapshot) -> bool:
        if game_state.game.consul_for_life_appointed:
            return False
        return get_consul_for_life_appointee(game_state.senators) is not None

    @classmethod
    def execute(
        cls, game_id: int, snapshot: GameStateSnapshot, random_resolver: RandomResolver
    ) -> EffectResult:
        senators = list(
            Senator.objects.filter(game=game_id, alive=True).select_related("faction")
        )
        appointee = get_consul_for_life_appointee(senators)
        if appointee is None:
            return EffectResult(executed=False)
        grant_consul_for_life(game_id, appointee.id, appointed=True)
        return EffectResult()
