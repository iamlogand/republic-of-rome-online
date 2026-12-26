from typing import List, Tuple

from rorapp.classes.pending_decision_description import PendingDecisionDescription
from rorapp.game_state.game_state_snapshot import GameStateSnapshot
from rorapp.models import Game, Senator
from rorapp.pending_decisions.meta.base import PendingDecisionBase


class ProsecutorRoleConsentPendingDecision(PendingDecisionBase):
    PRIORITY = 0

    @classmethod
    def get_decisions(
        cls, snapshot: GameStateSnapshot
    ) -> List[Tuple[int, str]]:
        if snapshot.game.phase != Game.Phase.SENATE:
            return []

        faction_ids = {
            s.faction_id
            for s in snapshot.senators
            if s.has_status_item(Senator.StatusItem.CONSENT_REQUIRED)
            and s.faction_id is not None
        }
        if not faction_ids:
            return []

        if snapshot.game.sub_phase != Game.SubPhase.PROSECUTION:
            return []

        return [
            (fid, PendingDecisionDescription.PROSECUTOR_ROLE) for fid in faction_ids
        ]
