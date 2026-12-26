from typing import Any, ClassVar, Dict, List, Optional

from rorapp.classes.random_resolver import RandomResolver
from rorapp.game_state.game_state_snapshot import GameStateSnapshot
from rorapp.models import AvailableAction, Faction


class ExecutionResult:
    success: bool
    message: str

    def __init__(self, success: bool = True, message: str = ""):
        self.success = success
        self.message = message


class ActionBase:
    # Name is used for the button and the dialog title, if there is a dialog.
    NAME: ClassVar[str]

    # Generally, primary actions are positioned on the left (lower number),
    # while secondary actions are positioned on the right (higher number).
    POSITION: ClassVar[int] = 5

    # When set, the engine will auto-submit a BUILDING motion matching these
    # filters before calling execute(), if no proposal is currently active.
    MOTION_SUBMIT_FILTER: ClassVar[Optional[Dict[str, Any]]] = None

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
        cls, game_state: GameStateSnapshot, faction_id: int
    ) -> Optional[Faction]:
        """
        This validates whether the action should be available to the player,
        not whether the completed action is valid.

        To reduce DB load, this method's implementation should use the game state snapshot when possible.
        """
        return None

    @classmethod
    def get_schema(
        cls, snapshot: GameStateSnapshot, faction: Faction
    ) -> List[AvailableAction]:
        """
        Build the UI schema for this action.

        Called only when is_allowed() has already returned a Faction,
        so implementations can assume the action is permitted.
        May still return [] if no valid options exist.
        """
        return []

    @classmethod
    def execute(
        cls,
        game_id: int,
        faction_id: int,
        snapshot: GameStateSnapshot,
        selection: Dict[str, Any],
        random_resolver: RandomResolver,
    ) -> ExecutionResult:
        return ExecutionResult(False, "Not implemented")
