from typing import List, Tuple

from rorapp.classes.pending_decision_description import PendingDecisionDescription
from rorapp.game_state.game_state_snapshot import GameStateSnapshot
from rorapp.helpers.hot.active_motion import get_voting_motion, motion_has_measure_type
from rorapp.models import Game, Measure, Senator
from rorapp.pending_decisions.meta.base import PendingDecisionBase


class RiskyCommandConsentPendingDecision(PendingDecisionBase):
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

        # Fallback: none of the other consent types apply
        motion = get_voting_motion(snapshot.motions)
        if motion and motion_has_measure_type(motion, Measure.Type.ELECT_GOVERNOR):
            return []
        if snapshot.game.sub_phase == Game.SubPhase.PROSECUTION:
            return []
        if motion and motion_has_measure_type(motion, Measure.Type.PASS_LAND_BILL):
            return []

        return [
            (fid, PendingDecisionDescription.RISKY_COMMAND) for fid in faction_ids
        ]
