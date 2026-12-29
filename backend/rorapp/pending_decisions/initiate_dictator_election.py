from typing import List, Tuple

from rorapp.classes.pending_decision_description import PendingDecisionDescription
from rorapp.game_state.game_state_snapshot import GameStateSnapshot
from rorapp.helpers.hot.active_motion import (
    has_active_proposal,
    unsubmitted_tribune_owner_ids,
)
from rorapp.helpers.hot.presiding_magistrate import find_presiding_magistrate_faction
from rorapp.models import Game
from rorapp.pending_decisions.meta.base import PendingDecisionBase


class InitiateDictatorElectionPendingDecision(PendingDecisionBase):
    PRIORITY = 20

    @classmethod
    def get_decisions(
        cls, snapshot: GameStateSnapshot
    ) -> List[Tuple[int, str]]:
        game = snapshot.game
        if game.phase != Game.Phase.SENATE:
            return []
        if game.sub_phase != Game.SubPhase.DICTATOR_ELECTION:
            return []
        if has_active_proposal(snapshot.motions):
            return []

        pm_faction = find_presiding_magistrate_faction(snapshot)
        owners = unsubmitted_tribune_owner_ids(snapshot.motions)
        if pm_faction and not (owners - {pm_faction.id}):
            return [(pm_faction.id, PendingDecisionDescription.NOMINATE_DICTATOR)]

        return []
