from typing import List, Tuple

from rorapp.classes.faction_status_item import FactionStatusItem
from rorapp.classes.pending_decision_description import PendingDecisionDescription
from rorapp.game_state.game_state_snapshot import GameStateSnapshot
from rorapp.helpers.active_motion import has_active_proposal
from rorapp.models import Game, Senator
from rorapp.pending_decisions.meta.base import PendingDecisionBase


class SenateVotingPendingDecision(PendingDecisionBase):
    PRIORITY = 15

    @classmethod
    def get_decisions(
        cls, snapshot: GameStateSnapshot
    ) -> List[Tuple[int, str]]:
        game = snapshot.game
        if game.phase != Game.Phase.SENATE:
            return []
        if game.sub_phase == Game.SubPhase.ASSASSINATION_RESOLUTION:
            return []
        if not has_active_proposal(game):
            return []

        # Consent must resolve first — don't show voting decisions
        if any(
            s.has_status_item(Senator.StatusItem.CONSENT_REQUIRED)
            for s in snapshot.senators
        ):
            return []

        # Called faction votes
        for faction in snapshot.factions:
            if faction.has_status_item(FactionStatusItem.CALLED_TO_VOTE):
                return [(faction.id, PendingDecisionDescription.CAST_VOTE)]

        # Presiding magistrate calls or casts the final vote
        pm_faction = cls._find_pm_faction(snapshot)
        if pm_faction and not pm_faction.has_status_item(FactionStatusItem.DONE):
            others_not_done = any(
                f
                for f in snapshot.factions
                if f.id != pm_faction.id
                and not f.has_status_item(FactionStatusItem.DONE)
            )
            if others_not_done:
                return [
                    (
                        pm_faction.id,
                        PendingDecisionDescription.CALL_FACTION_TO_VOTE,
                    )
                ]
            return [(pm_faction.id, PendingDecisionDescription.CAST_VOTE)]

        return []

    @staticmethod
    def _find_pm_faction(snapshot: GameStateSnapshot):
        for s in snapshot.senators:
            if (
                s.has_title(Senator.Title.PRESIDING_MAGISTRATE)
                and s.faction_id is not None
            ):
                return snapshot.get_faction(s.faction_id)
        return None
