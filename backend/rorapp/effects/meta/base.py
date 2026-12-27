from dataclasses import dataclass, field
from typing import ClassVar

from rorapp.classes.random_resolver import RandomResolver
from rorapp.game_state.game_state_snapshot import GameStateSnapshot


@dataclass
class EffectResult:
    executed: bool = True
    new_building_motion_ids: list[int] = field(default_factory=list)
    new_passed_motion_ids: list[int] = field(default_factory=list)


class EffectBase:

    PRIORITY: ClassVar[int]

    _required_overrides = frozenset({"PRIORITY", "validate", "execute"})

    def __init_subclass__(cls, **kwargs: object) -> None:
        super().__init_subclass__(**kwargs)
        missing = {
            name for name in cls._required_overrides if name not in cls.__dict__
        }
        if missing:
            raise TypeError(
                f"{cls.__name__} must implement: {', '.join(sorted(missing))}"
            )

    @classmethod
    def validate(cls, game_state: GameStateSnapshot) -> bool:
        """To reduce DB load, this method's implementation should use the game state snapshot when possible."""
        return False

    @classmethod
    def execute(
        cls, game_id: int, snapshot: GameStateSnapshot, random_resolver: RandomResolver
    ) -> EffectResult:
        return EffectResult(executed=False)
