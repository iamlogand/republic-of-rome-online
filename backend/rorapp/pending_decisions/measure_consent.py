from typing import List, Tuple

from rorapp.classes.pending_decision_description import PendingDecisionDescription
from rorapp.game_state.game_state_snapshot import GameStateSnapshot
from rorapp.helpers.hot.active_motion import get_building_motion
from rorapp.helpers.hot.consent import pending_request, requestable
from rorapp.models import Game
from rorapp.pending_decisions.meta.base import PendingDecisionBase


class MeasureConsentPendingDecision(PendingDecisionBase):
    PRIORITY = 0

    @classmethod
    def get_decisions(
        cls, snapshot: GameStateSnapshot
    ) -> List[Tuple[int, str]]:
        if snapshot.game.phase != Game.Phase.SENATE:
            return []

        pending = pending_request(snapshot)
        if pending and pending[1].faction_id:
            return [(pending[1].faction_id, PendingDecisionDescription.MEASURE_CONSENT)]

        motion = get_building_motion(snapshot.motions)
        if motion and requestable(snapshot, motion.owner_id):
            return [(motion.owner_id, PendingDecisionDescription.REQUEST_CONSENT)]
        return []
