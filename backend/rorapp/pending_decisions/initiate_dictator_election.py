from typing import List, Tuple

from rorapp.classes.faction_status_item import FactionStatusItem
from rorapp.classes.pending_decision_description import PendingDecisionDescription
from rorapp.game_state.game_state_snapshot import GameStateSnapshot
from rorapp.helpers.hot.active_motion import has_active_proposal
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
        if pm_faction and not any(
            f
            for f in snapshot.factions
            if f.id != pm_faction.id
            and f.has_status_item(FactionStatusItem.PLAYED_TRIBUNE)
        ):
            return [(pm_faction.id, PendingDecisionDescription.NOMINATE_DICTATOR)]

        return []
