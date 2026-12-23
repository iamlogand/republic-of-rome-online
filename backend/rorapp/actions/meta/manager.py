from typing import List, Type

from rorapp.actions.meta.base import ActionBase
from rorapp.actions.meta.registry import action_registry
from rorapp.game_state.game_state_snapshot import GameStateSnapshot
from rorapp.models import AvailableAction
from rorapp.models.game import Game
from rorapp.models.pending_decision import PendingDecision
from rorapp.pending_decisions.meta.manager import compute_pending_decisions


def manage_actions(game_id: int) -> None:
    snapshot = GameStateSnapshot(game_id)

    actions: List[Type[ActionBase]] = action_registry

    available_actions: List[AvailableAction] = []
    if snapshot.game.finished_on is None:
        for action_cls in actions:
            for faction in snapshot.factions:
                available_actions.extend(action_cls.get_schema(snapshot, faction.id))

    AvailableAction.objects.filter(game=snapshot.game).delete()
    if available_actions:
        AvailableAction.objects.bulk_create(available_actions)

    PendingDecision.objects.filter(game=snapshot.game).delete()
    if snapshot.game.finished_on is None:
        pending_decisions = compute_pending_decisions(snapshot)
        if pending_decisions:
            PendingDecision.objects.bulk_create(pending_decisions.values())

    game = Game.objects.get(id=game_id)
    game.step += 1
    game.save()
