from typing import List, Tuple

from rorapp.classes.pending_decision_description import PendingDecisionDescription
from rorapp.game_state.game_state_snapshot import GameStateSnapshot
from rorapp.models import Game, Senator
from rorapp.pending_decisions.meta.base import PendingDecisionBase


class PopulationPendingDecision(PendingDecisionBase):
    PRIORITY = 50

    @classmethod
    def get_decisions(
        cls, snapshot: GameStateSnapshot
    ) -> List[Tuple[int, str]]:
        game = snapshot.game
        if game.phase != Game.Phase.POPULATION:
            return []

        if game.sub_phase == Game.SubPhase.STATE_OF_REPUBLIC_SPEECH:
            hrao = next(
                (
                    s
                    for s in snapshot.senators
                    if s.alive and s.has_title(Senator.Title.HRAO)
                ),
                None,
            )
            if hrao and hrao.faction_id is not None:
                return [
                    (
                        hrao.faction_id,
                        PendingDecisionDescription.STATE_OF_REPUBLIC_SPEECH,
                    )
                ]

        return []
