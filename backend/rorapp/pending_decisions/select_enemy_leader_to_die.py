from typing import List, Tuple

from rorapp.classes.pending_decision_description import PendingDecisionDescription
from rorapp.game_state.game_state_snapshot import GameStateSnapshot
from rorapp.models import Game, Senator
from rorapp.pending_decisions.meta.base import PendingDecisionBase


class SelectEnemyLeaderToDiePendingDecision(PendingDecisionBase):
    PRIORITY = 50

    @classmethod
    def get_decisions(
        cls, snapshot: GameStateSnapshot
    ) -> List[Tuple[int, str]]:
        game = snapshot.game
        if game.phase != Game.Phase.FORUM:
            return []
        if game.sub_phase != Game.SubPhase.ENEMY_LEADER_DIES:
            return []

        hrao = next(
            (s for s in snapshot.senators if s.has_title(Senator.Title.HRAO)),
            None,
        )
        if hrao and hrao.faction_id is not None:
            return [
                (hrao.faction_id, PendingDecisionDescription.SELECT_ENEMY_LEADER_TO_DIE)
            ]

        return []
