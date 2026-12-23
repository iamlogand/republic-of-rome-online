from typing import Any, ClassVar, Dict, List, Optional

from rorapp.actions.meta.execution_result import ExecutionResult
from rorapp.classes.random_resolver import RandomResolver
from rorapp.game_state.game_state_live import GameStateLive
from rorapp.game_state.game_state_snapshot import GameStateSnapshot
from rorapp.models import AvailableAction, Faction


class ActionBase:
    # Name is used for the button and the dialog title, if there is a dialog.
    NAME: ClassVar[str]

    # Generally, interesting actions are positioned on the left (lower number),
    # whilst boring actions are positioned on the right (higher number).
    POSITION: ClassVar[int] = 5

    _required_overrides = frozenset({"NAME", "is_allowed", "get_schema", "execute"})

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
    def is_allowed(
        cls, game_state: GameStateLive | GameStateSnapshot, faction_id: int
    ) -> Optional[Faction]:
        """
        This validates whether the action should be available to the player,
        not whether the completed action is valid.

        To reduce DB load, this method's implementation should use the game state snapshot when possible.
        """
        return None

    @classmethod
    def get_schema(
        cls, game_state_snapshot: GameStateSnapshot, faction_id: int
    ) -> List[AvailableAction]:
        """
        To reduce DB load, this method's implementation should use the game state snapshot when possible.
        Returns a list of AvailableActions (empty list if action is not allowed).
        """
        return []

    @classmethod
    def execute(
        cls,
        game_id: int,
        faction_id: int,
        selection: Dict[str, Any],
        random_resolver: RandomResolver,
    ) -> ExecutionResult:
        return ExecutionResult(False, "Not implemented")
