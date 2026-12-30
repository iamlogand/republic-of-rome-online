from typing import List, Tuple

from rorapp.classes.pending_decision_description import PendingDecisionDescription
from rorapp.game_state.game_state_snapshot import GameStateSnapshot
from rorapp.models import Game, Senator
from rorapp.pending_decisions.meta.base import PendingDecisionBase


class ResolveUnanimousDefeatPendingDecision(PendingDecisionBase):
    PRIORITY = 1

    @classmethod
    def get_decisions(
        cls, snapshot: GameStateSnapshot
    ) -> List[Tuple[int, str]]:
        if snapshot.game.phase != Game.Phase.SENATE:
            return []

        for senator in snapshot.senators:
            if (
                senator.has_status_item(Senator.StatusItem.UNANIMOUSLY_DEFEATED)
                and senator.faction_id is not None
            ):
                return [
                    (
                        senator.faction_id,
                        PendingDecisionDescription.RESOLVE_UNANIMOUS_DEFEAT,
                    )
                ]

        return []
