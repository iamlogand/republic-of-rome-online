from typing import List, Tuple

from rorapp.classes.pending_decision_description import PendingDecisionDescription
from rorapp.game_state.game_state_snapshot import GameStateSnapshot
from rorapp.helpers.hot.faction_senators import get_faction_senators
from rorapp.models import Game, Senator
from rorapp.pending_decisions.meta.base import PendingDecisionBase


class ContinuePersuasionPendingDecision(PendingDecisionBase):
    PRIORITY = 50

    @classmethod
    def get_decisions(
        cls, snapshot: GameStateSnapshot
    ) -> List[Tuple[int, str]]:
        game = snapshot.game
        if game.phase != Game.Phase.FORUM:
            return []
        if game.sub_phase != Game.SubPhase.PERSUASION_DECISION:
            return []

        for faction in snapshot.factions:
            if any(
                s.has_status_item(Senator.StatusItem.PERSUADER)
                for s in get_faction_senators(snapshot.senators, faction.id)
            ):
                return [(faction.id, PendingDecisionDescription.CONTINUE_PERSUASION)]

        return []
