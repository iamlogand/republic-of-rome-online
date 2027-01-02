from typing import List, Tuple

from rorapp.classes.pending_decision_description import PendingDecisionDescription
from rorapp.game_state.game_state_snapshot import GameStateSnapshot
from rorapp.helpers.hot.faction_cards import count_excess_faction_cards
from rorapp.models import Game
from rorapp.pending_decisions.meta.base import PendingDecisionBase


class DiscardFactionCardsPendingDecision(PendingDecisionBase):
    PRIORITY = 50

    @classmethod
    def get_decisions(
        cls, snapshot: GameStateSnapshot
    ) -> List[Tuple[int, str]]:
        game = snapshot.game
        if game.phase != Game.Phase.REVOLUTION:
            return []
        if game.sub_phase != Game.SubPhase.FACTION_CARD_DISCARD:
            return []

        return [
            (faction.id, PendingDecisionDescription.DISCARD_FACTION_CARDS)
            for faction in snapshot.factions
            if count_excess_faction_cards(faction) > 0
        ]
