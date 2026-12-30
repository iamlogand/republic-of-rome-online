from typing import List, Tuple

from rorapp.classes.pending_decision_description import PendingDecisionDescription
from rorapp.game_state.game_state_snapshot import GameStateSnapshot
from rorapp.helpers.hot.active_motion import get_building_motion
from rorapp.models import Game
from rorapp.pending_decisions.meta.base import PendingDecisionBase


class NominateGovernorsPendingDecision(PendingDecisionBase):
    PRIORITY = 10

    @classmethod
    def get_decisions(
        cls, snapshot: GameStateSnapshot
    ) -> List[Tuple[int, str]]:
        game = snapshot.game
        if game.phase != Game.Phase.SENATE:
            return []
        if game.sub_phase != Game.SubPhase.GOVERNOR_ELECTIONS:
            return []

        motion = get_building_motion(snapshot.motions)
        if not motion:
            return []

        return [(motion.owner_id, PendingDecisionDescription.NOMINATE_GOVERNORS)]
