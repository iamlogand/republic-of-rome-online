from typing import List, Tuple

from rorapp.classes.pending_decision_description import PendingDecisionDescription
from rorapp.game_state.game_state_snapshot import GameStateSnapshot
from rorapp.helpers.hot.active_motion import has_active_proposal
from rorapp.models import Game, Senator
from rorapp.pending_decisions.meta.base import PendingDecisionBase


class AssignConsularOfficesPendingDecision(PendingDecisionBase):
    PRIORITY = 5

    @classmethod
    def get_decisions(
        cls, snapshot: GameStateSnapshot
    ) -> List[Tuple[int, str]]:
        game = snapshot.game
        if game.phase != Game.Phase.SENATE:
            return []
        if game.sub_phase != Game.SubPhase.CONSULAR_ELECTION:
            return []
        if has_active_proposal(snapshot.motions):
            return []

        by_faction: dict[int, list] = {}
        for s in snapshot.senators:
            if (
                s.has_status_item(Senator.StatusItem.INCOMING_CONSUL)
                and s.faction_id is not None
            ):
                by_faction.setdefault(s.faction_id, []).append(s)

        for faction_id, senators in by_faction.items():
            if len(senators) == 2:
                return [
                    (faction_id, PendingDecisionDescription.ASSIGN_CONSULAR_OFFICES)
                ]

        return []
