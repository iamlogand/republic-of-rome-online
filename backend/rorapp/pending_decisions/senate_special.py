from typing import List, Tuple

from rorapp.classes.faction_status_item import FactionStatusItem
from rorapp.classes.pending_decision_description import PendingDecisionDescription
from rorapp.game_state.game_state_snapshot import GameStateSnapshot
from rorapp.models import Game, Senator
from rorapp.pending_decisions.meta.base import PendingDecisionBase


class SenateSpecialPendingDecision(PendingDecisionBase):
    PRIORITY = 50

    @classmethod
    def get_decisions(
        cls, snapshot: GameStateSnapshot
    ) -> List[Tuple[int, str]]:
        game = snapshot.game
        if game.phase != Game.Phase.SENATE:
            return []

        # Assassination resolution — faction with targeted senator
        if game.sub_phase == Game.SubPhase.ASSASSINATION_RESOLUTION:
            for faction in snapshot.factions:
                if faction.has_status_item(FactionStatusItem.AWAITING_DECISION):
                    return [
                        (
                            faction.id,
                            PendingDecisionDescription.PLAY_SECRET_BODYGUARD,
                        )
                    ]

        # Repopulation — select senator
        if game.sub_phase == Game.SubPhase.REPOPULATION:
            for faction in snapshot.factions:
                if faction.has_status_item(FactionStatusItem.AWAITING_DECISION):
                    return [
                        (
                            faction.id,
                            PendingDecisionDescription.SELECT_SENATOR,
                        )
                    ]

        # New alliance resolution
        if game.sub_phase == Game.SubPhase.NEW_ALLIANCE:
            for faction in snapshot.factions:
                if faction.has_status_item(FactionStatusItem.AWAITING_DECISION):
                    return [
                        (
                            faction.id,
                            PendingDecisionDescription.RESOLVE_NEW_ALLIANCE,
                        )
                    ]

        return []
