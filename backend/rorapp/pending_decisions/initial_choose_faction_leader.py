from typing import List, Tuple

from rorapp.classes.faction_status_item import FactionStatusItem
from rorapp.classes.pending_decision_description import PendingDecisionDescription
from rorapp.game_state.game_state_snapshot import GameStateSnapshot
from rorapp.models import Game
from rorapp.pending_decisions.meta.base import PendingDecisionBase


class InitialChooseFactionLeaderPendingDecision(PendingDecisionBase):
    PRIORITY = 50

    @classmethod
    def get_decisions(
        cls, snapshot: GameStateSnapshot
    ) -> List[Tuple[int, str]]:
        game = snapshot.game
        if game.phase != Game.Phase.INITIAL:
            return []
        if game.sub_phase != Game.SubPhase.FACTION_LEADER:
            return []

        return [
            (faction.id, PendingDecisionDescription.CHOOSE_FACTION_LEADER)
            for faction in snapshot.factions
            if not faction.has_status_item(FactionStatusItem.DONE)
        ]
