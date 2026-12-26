from typing import Dict, Tuple

from rorapp.game_state.game_state_snapshot import GameStateSnapshot
from rorapp.models.pending_decision import PendingDecision
from rorapp.pending_decisions.meta.registry import pending_decision_registry


def compute_pending_decisions(
    snapshot: GameStateSnapshot,
) -> Dict[int, PendingDecision]:
    results: Dict[int, Tuple[int, PendingDecision]] = {}

    for provider_cls in pending_decision_registry:
        for faction_id, description in provider_cls.get_decisions(snapshot):
            current = results.get(faction_id)
            if current is None or provider_cls.PRIORITY < current[0]:
                faction = snapshot.get_faction(faction_id)
                if faction:
                    results[faction_id] = (
                        provider_cls.PRIORITY,
                        PendingDecision(
                            game=snapshot.game,
                            faction=faction,
                            description=description,
                        ),
                    )

    return {fid: pd for fid, (_, pd) in results.items()}
