from typing import ClassVar, List, Tuple

from rorapp.game_state.game_state_snapshot import GameStateSnapshot


class PendingDecisionBase:
    PRIORITY: ClassVar[int]

    _required_overrides = frozenset({"PRIORITY", "get_decisions"})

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
    def get_decisions(
        cls, snapshot: GameStateSnapshot
    ) -> List[Tuple[int, str]]:
        """Return (faction_id, description) pairs for all relevant factions."""
        return []
