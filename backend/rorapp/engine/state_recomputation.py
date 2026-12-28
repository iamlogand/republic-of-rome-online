from typing import Dict

from django.db.models import F

from rorapp.actions.meta.registry import action_registry
from rorapp.game_state.game_state_snapshot import GameStateSnapshot
from rorapp.models import AvailableAction, Game
from rorapp.models.pending_decision import PendingDecision
from rorapp.pending_decisions.meta.registry import pending_decision_registry


def compute_pending_decisions(
    snapshot: GameStateSnapshot,
) -> Dict[int, PendingDecision]:
    results: Dict[int, PendingDecision] = {}
    priorities: Dict[int, int] = {}

    for provider_cls in pending_decision_registry:
        for faction_id, description in provider_cls.get_decisions(snapshot):
            if faction_id not in priorities or provider_cls.PRIORITY < priorities[faction_id]:
                faction = snapshot.get_faction(faction_id)
                if faction:
                    priorities[faction_id] = provider_cls.PRIORITY
                    results[faction_id] = PendingDecision(
                        game=snapshot.game,
                        faction=faction,
                        description=description,
                    )

    if not priorities:
        return results

    # Only keep decisions at the global highest-priority (lowest number) tier.
    min_priority = min(priorities.values())
    return {
        fid: pd for fid, pd in results.items() if priorities[fid] == min_priority
    }


def recompute_state(game_id: int) -> None:
    snapshot = GameStateSnapshot(game_id)

    # Actions
    available_actions = []
    if snapshot.game.finished_on is None:
        for action_cls in action_registry:
            for faction in snapshot.factions:
                allowed_faction = action_cls.is_allowed(snapshot, faction.id)
                if allowed_faction:
                    available_actions.extend(
                        action_cls.get_schema(snapshot, allowed_faction)
                    )

    AvailableAction.objects.filter(game=snapshot.game).delete()
    if available_actions:
        AvailableAction.objects.bulk_create(available_actions)

    # Pending decisions
    PendingDecision.objects.filter(game=snapshot.game).delete()
    if snapshot.game.finished_on is None:
        pending_decisions = compute_pending_decisions(snapshot)
        if pending_decisions:
            PendingDecision.objects.bulk_create(pending_decisions.values())

    # Step (atomic increment to avoid lost updates under concurrency)
    Game.objects.filter(id=game_id).update(step=F("step") + 1)
