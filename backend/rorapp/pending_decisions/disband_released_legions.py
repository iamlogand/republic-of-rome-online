from typing import List, Tuple

from rorapp.classes.faction_status_item import FactionStatusItem
from rorapp.classes.pending_decision_description import PendingDecisionDescription
from rorapp.game_state.game_state_snapshot import GameStateSnapshot
from rorapp.models import Game
from rorapp.pending_decisions.meta.base import PendingDecisionBase


class DisbandReleasedLegionsPendingDecision(PendingDecisionBase):
    PRIORITY = 50

    @classmethod
    def get_decisions(
        cls, snapshot: GameStateSnapshot
    ) -> List[Tuple[int, str]]:
        game = snapshot.game
        if game.phase != Game.Phase.REVENUE:
            return []
        if game.sub_phase != Game.SubPhase.RELEASED_LEGIONS_DISBANDMENT:
            return []

        for faction in snapshot.factions:
            if faction.has_status_item(FactionStatusItem.AWAITING_DECISION):
                return [
                    (faction.id, PendingDecisionDescription.DISBAND_RELEASED_LEGIONS)
                ]

        return []
