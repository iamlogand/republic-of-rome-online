from typing import Any, Dict

from rorapp.actions.meta.base import ExecutionResult
from rorapp.actions.meta.registry import action_registry
from rorapp.classes.random_resolver import RandomResolver
from rorapp.engine.tick import tick
from rorapp.game_state.game_state_snapshot import GameStateSnapshot


def submit_action(
    game_id: int,
    faction_id: int,
    action_base_name: str,
    selection: Dict[str, Any],
    random_resolver: RandomResolver,
) -> ExecutionResult:
    """Single entry point for executing a player action.

    Looks up the action class, checks is_allowed, delegates to the
    action's execute(), and runs a tick on success.
    """
    result = _prepare_and_execute(
        game_id, faction_id, action_base_name, selection, random_resolver
    )
    if result.success:
        tick(game_id, random_resolver)
    return result


def execute_action(
    game_id: int,
    faction_id: int,
    action_base_name: str,
    selection: Dict[str, Any],
    random_resolver: RandomResolver,
) -> ExecutionResult:
    """Execute a player action without running a tick afterward.

    Same as submit_action but skips the post-success tick.
    Useful for testing intermediate state between execute and tick.
    """
    return _prepare_and_execute(
        game_id, faction_id, action_base_name, selection, random_resolver
    )


def _prepare_and_execute(
    game_id: int,
    faction_id: int,
    action_base_name: str,
    selection: Dict[str, Any],
    random_resolver: RandomResolver,
) -> ExecutionResult:
    """Shared core of submit_action / execute_action."""
    snapshot = GameStateSnapshot(game_id)
    action_cls = None
    for cls in action_registry:
        if cls.NAME == action_base_name:
            if cls.is_allowed(snapshot, faction_id):
                action_cls = cls
                break
    if action_cls is None:
        return ExecutionResult(False, "Action not allowed")

    return action_cls.execute(game_id, faction_id, snapshot, selection, random_resolver)
