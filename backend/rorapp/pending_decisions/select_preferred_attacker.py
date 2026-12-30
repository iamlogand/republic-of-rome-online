from typing import List, Tuple

from rorapp.classes.faction_status_item import FactionStatusItem
from rorapp.classes.pending_decision_description import PendingDecisionDescription
from rorapp.game_state.game_state_snapshot import GameStateSnapshot
from rorapp.models import Game, Senator
from rorapp.pending_decisions.meta.base import PendingDecisionBase


class SelectPreferredAttackerPendingDecision(PendingDecisionBase):
    PRIORITY = 50

    @classmethod
    def get_decisions(
        cls, snapshot: GameStateSnapshot
    ) -> List[Tuple[int, str]]:
        game = snapshot.game
        if game.phase != Game.Phase.COMBAT:
            return []
        if game.sub_phase != Game.SubPhase.RESOLUTION:
            return []

        # Land battle decisions take precedence — skip if any exist
        if any(
            s.has_status_item(Senator.StatusItem.CONSIDERING_LAND_BATTLE)
            for s in snapshot.senators
        ):
            return []

        results: List[Tuple[int, str]] = []
        for faction in snapshot.factions:
            if not faction.has_status_item(FactionStatusItem.DONE) and any(
                c.imminent and c.commander and c.commander.faction == faction
                for c in snapshot.campaigns
            ):
                results.append(
                    (faction.id, PendingDecisionDescription.SELECT_PREFERRED_ATTACKER)
                )

        return results
