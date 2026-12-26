from typing import List, Tuple

from rorapp.classes.faction_status_item import FactionStatusItem
from rorapp.classes.pending_decision_description import PendingDecisionDescription
from rorapp.game_state.game_state_snapshot import GameStateSnapshot
from rorapp.models import Game, Senator
from rorapp.pending_decisions.meta.base import PendingDecisionBase


class RevenuePendingDecision(PendingDecisionBase):
    PRIORITY = 50

    @classmethod
    def get_decisions(
        cls, snapshot: GameStateSnapshot
    ) -> List[Tuple[int, str]]:
        game = snapshot.game
        if game.phase != Game.Phase.REVENUE:
            return []

        sub_phase = game.sub_phase

        # Rebel legions release — faction with AWAITING_DECISION
        if sub_phase == Game.SubPhase.REBEL_LEGIONS_RELEASE:
            for faction in snapshot.factions:
                if faction.has_status_item(FactionStatusItem.AWAITING_DECISION):
                    return [
                        (
                            faction.id,
                            PendingDecisionDescription.RELEASE_REBEL_LEGIONS,
                        )
                    ]

        # Released legions disbandment — faction with AWAITING_DECISION
        if sub_phase == Game.SubPhase.RELEASED_LEGIONS_DISBANDMENT:
            for faction in snapshot.factions:
                if faction.has_status_item(FactionStatusItem.AWAITING_DECISION):
                    return [
                        (
                            faction.id,
                            PendingDecisionDescription.DISBAND_RELEASED_LEGIONS,
                        )
                    ]

        # Redistribution — all factions not done
        if sub_phase == Game.SubPhase.REDISTRIBUTION:
            results: List[Tuple[int, str]] = []
            for faction in snapshot.factions:
                if not faction.has_status_item(FactionStatusItem.DONE):
                    results.append(
                        (
                            faction.id,
                            PendingDecisionDescription.FINISH_REDISTRIBUTION,
                        )
                    )
            return results

        return []
