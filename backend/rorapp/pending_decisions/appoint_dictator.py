from typing import List, Tuple

from rorapp.classes.faction_status_item import FactionStatusItem
from rorapp.classes.pending_decision_description import PendingDecisionDescription
from rorapp.game_state.game_state_snapshot import GameStateSnapshot
from rorapp.models import Game, Senator
from rorapp.pending_decisions.meta.base import PendingDecisionBase


class AppointDictatorPendingDecision(PendingDecisionBase):
    PRIORITY = 5

    @classmethod
    def get_decisions(
        cls, snapshot: GameStateSnapshot
    ) -> List[Tuple[int, str]]:
        game = snapshot.game
        if game.phase != Game.Phase.SENATE:
            return []
        if game.sub_phase != Game.SubPhase.DICTATOR_APPOINTMENT:
            return []

        for s in snapshot.senators:
            if s.faction_id is None:
                continue
            faction = snapshot.get_faction(s.faction_id)
            if faction is None:
                continue
            if faction.has_status_item(FactionStatusItem.SKIPPED) or faction.has_status_item(
                FactionStatusItem.DONE
            ):
                continue
            if s.has_title(Senator.Title.ROME_CONSUL) or s.has_title(
                Senator.Title.FIELD_CONSUL
            ):
                return [(s.faction_id, PendingDecisionDescription.APPOINT_DICTATOR)]

        return []
