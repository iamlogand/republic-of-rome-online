from typing import List, Tuple

from rorapp.classes.faction_status_item import FactionStatusItem
from rorapp.classes.pending_decision_description import PendingDecisionDescription
from rorapp.game_state.game_state_snapshot import GameStateSnapshot
from rorapp.models import Game
from rorapp.pending_decisions.meta.base import PendingDecisionBase


class FinishCardTradingPendingDecision(PendingDecisionBase):
    PRIORITY = 50

    @classmethod
    def get_decisions(
        cls, snapshot: GameStateSnapshot
    ) -> List[Tuple[int, str]]:
        game = snapshot.game
        if game.phase != Game.Phase.REVOLUTION:
            return []
        if game.sub_phase != Game.SubPhase.CARD_TRADING:
            return []

        return [
            (faction.id, PendingDecisionDescription.FINISH_CARD_TRADING)
            for faction in snapshot.factions
            if not faction.has_status_item(FactionStatusItem.DONE)
        ]
