from typing import List, Tuple

from rorapp.classes.pending_decision_description import PendingDecisionDescription
from rorapp.game_state.game_state_snapshot import GameStateSnapshot
from rorapp.helpers.hot.active_motion import (
    faction_is_called_to_vote,
    faction_is_done_voting,
    has_active_proposal,
)
from rorapp.helpers.hot.presiding_magistrate import find_presiding_magistrate_faction
from rorapp.models import Game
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

        # Called faction votes
        for faction in snapshot.factions:
            if faction_is_called_to_vote(snapshot.motions, faction.id):
                return [(faction.id, PendingDecisionDescription.CAST_VOTE)]

        # Presiding magistrate casts the final vote when all others are done
        pm_faction = find_presiding_magistrate_faction(snapshot)
        if pm_faction and not faction_is_done_voting(snapshot.motions, pm_faction.id):
            others_not_done = any(
                f
                for f in snapshot.factions
                if f.id != pm_faction.id
                and not faction_is_done_voting(snapshot.motions, f.id)
            )
            if not others_not_done:
                return [(pm_faction.id, PendingDecisionDescription.CAST_VOTE)]

        return []
