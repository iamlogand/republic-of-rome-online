from typing import List, Tuple

from rorapp.classes.faction_status_item import FactionStatusItem
from rorapp.classes.pending_decision_description import PendingDecisionDescription
from rorapp.game_state.game_state_snapshot import GameStateSnapshot
from rorapp.helpers.hot.active_motion import has_active_proposal
from rorapp.helpers.hot.presiding_magistrate import find_presiding_magistrate_faction
from rorapp.models import Game, Senator
from rorapp.pending_decisions.meta.base import PendingDecisionBase


class CastVotePendingDecision(PendingDecisionBase):
    PRIORITY = 15

    @classmethod
    def get_decisions(
        cls, snapshot: GameStateSnapshot
    ) -> List[Tuple[int, str]]:
        game = snapshot.game
        if game.phase != Game.Phase.SENATE:
            return []
        if game.sub_phase == Game.SubPhase.ASSASSINATION_RESOLUTION:
            return []
        if not has_active_proposal(snapshot.motions):
            return []

        if any(
            s.has_status_item(Senator.StatusItem.CONSENT_REQUIRED)
            for s in snapshot.senators
        ):
            return []

        # Called faction votes
        for faction in snapshot.factions:
            if faction.has_status_item(FactionStatusItem.CALLED_TO_VOTE):
                return [(faction.id, PendingDecisionDescription.CAST_VOTE)]

        # Presiding magistrate casts the final vote when all others are done
        pm_faction = find_presiding_magistrate_faction(snapshot)
        if pm_faction and not pm_faction.has_status_item(FactionStatusItem.DONE):
            others_not_done = any(
                f
                for f in snapshot.factions
                if f.id != pm_faction.id
                and not f.has_status_item(FactionStatusItem.DONE)
            )
            if not others_not_done:
                return [(pm_faction.id, PendingDecisionDescription.CAST_VOTE)]

        return []
