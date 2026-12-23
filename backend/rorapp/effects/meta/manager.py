from typing import Optional
from rorapp.actions.meta.manager import manage_actions
from rorapp.classes.random_resolver import RandomResolver, RealRandomResolver
from rorapp.effects.meta.registry import effect_registry
from rorapp.game_state.game_state_snapshot import GameStateSnapshot


def execute_effects_and_manage_actions(
    game_id: int, random_resolver: Optional[RandomResolver] = None
) -> None:
    random_resolver = random_resolver or RealRandomResolver()
    while True:
        snapshot = GameStateSnapshot(game_id)
        executed = False
        if snapshot.game.finished_on is None:
            for effect_cls in effect_registry:
                if effect_cls.validate(snapshot):
                    effect_cls.execute(game_id, random_resolver)
                    executed = True
                    break
        if not executed:
            manage_actions(game_id)
            return
