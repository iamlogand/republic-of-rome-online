from typing import List, Tuple

from rorapp.classes.pending_decision_description import PendingDecisionDescription
from rorapp.game_state.game_state_snapshot import GameStateSnapshot
from rorapp.models import Game, Senator
from rorapp.pending_decisions.meta.base import PendingDecisionBase


class AppointMasterOfHorsePendingDecision(PendingDecisionBase):
    PRIORITY = 5

    @classmethod
    def get_decisions(
        cls, snapshot: GameStateSnapshot
    ) -> List[Tuple[int, str]]:
        game = snapshot.game
        if game.phase != Game.Phase.SENATE:
            return []
        if game.sub_phase != Game.SubPhase.MASTER_OF_HORSE_APPOINTMENT:
            return []

        for s in snapshot.senators:
            if s.has_title(Senator.Title.DICTATOR) and s.faction_id is not None:
                return [
                    (s.faction_id, PendingDecisionDescription.APPOINT_MASTER_OF_HORSE)
                ]

        return []
