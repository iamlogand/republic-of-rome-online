from typing import List, Tuple

from rorapp.classes.faction_status_item import FactionStatusItem
from rorapp.classes.pending_decision_description import PendingDecisionDescription
from rorapp.game_state.game_state_snapshot import GameStateSnapshot
from rorapp.models import Game
from rorapp.pending_decisions.meta.base import PendingDecisionBase


class PlayCardsPendingDecision(PendingDecisionBase):
    PRIORITY = 50

    @classmethod
    def get_decisions(
        cls, snapshot: GameStateSnapshot
    ) -> List[Tuple[int, str]]:
        game = snapshot.game
        sub_phase = game.sub_phase

        if game.phase not in (Game.Phase.INITIAL, Game.Phase.REVOLUTION):
            return []

        # Faction leader selection — all factions not done (INITIAL only)
        if (
            game.phase == Game.Phase.INITIAL
            and sub_phase == Game.SubPhase.FACTION_LEADER
        ):
            return [
                (faction.id, PendingDecisionDescription.CHOOSE_FACTION_LEADER)
                for faction in snapshot.factions
                if not faction.has_status_item(FactionStatusItem.DONE)
            ]

        # Play statesmen and concessions — all factions awaiting decision
        if sub_phase == Game.SubPhase.PLAY_STATESMEN_CONCESSIONS:
            return [
                (
                    faction.id,
                    PendingDecisionDescription.PLAY_STATESMEN_AND_CONCESSIONS,
                )
                for faction in snapshot.factions
                if faction.has_status_item(FactionStatusItem.AWAITING_DECISION)
                and not faction.has_status_item(FactionStatusItem.DONE)
            ]

        return []
