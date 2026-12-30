from typing import List, Tuple

from rorapp.classes.faction_status_item import FactionStatusItem
from rorapp.classes.pending_decision_description import PendingDecisionDescription
from rorapp.game_state.game_state_snapshot import GameStateSnapshot
from rorapp.models import Game
from rorapp.pending_decisions.meta.base import PendingDecisionBase


class PayForInitiativePendingDecision(PendingDecisionBase):
    PRIORITY = 50

    @classmethod
    def get_decisions(
        cls, snapshot: GameStateSnapshot
    ) -> List[Tuple[int, str]]:
        game = snapshot.game
        if game.phase != Game.Phase.FORUM:
            return []
        if game.sub_phase != Game.SubPhase.INITIATIVE_AUCTION:
            return []

        # Bidding still in progress — auction winner doesn't pay yet
        if any(
            f.has_status_item(FactionStatusItem.CURRENT_BIDDER)
            for f in snapshot.factions
        ):
            return []

        for faction in snapshot.factions:
            if faction.has_status_item(FactionStatusItem.AUCTION_WINNER):
                return [(faction.id, PendingDecisionDescription.PAY_FOR_INITIATIVE)]

        return []
