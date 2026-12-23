from typing import List, Tuple

from rorapp.classes.faction_status_item import FactionStatusItem
from rorapp.classes.pending_decision_description import PendingDecisionDescription
from rorapp.game_state.game_state_snapshot import GameStateSnapshot
from rorapp.helpers.active_motion import has_active_proposal
from rorapp.models import Game, Senator
from rorapp.pending_decisions.meta.base import PendingDecisionBase


class SenateClosePendingDecision(PendingDecisionBase):
    PRIORITY = 20

    @classmethod
    def get_decisions(
        cls, snapshot: GameStateSnapshot
    ) -> List[Tuple[int, str]]:
        game = snapshot.game
        if game.phase != Game.Phase.SENATE:
            return []
        if has_active_proposal(game):
            return []

        sub_phase = game.sub_phase

        # Dictator election — PM can skip
        if sub_phase == Game.SubPhase.DICTATOR_ELECTION:
            pm_faction = cls._find_pm_faction(snapshot)
            if pm_faction and not any(
                f
                for f in snapshot.factions
                if f.id != pm_faction.id
                and f.has_status_item(FactionStatusItem.PLAYED_TRIBUNE)
            ):
                return [
                    (
                        pm_faction.id,
                        PendingDecisionDescription.NOMINATE_DICTATOR,
                    )
                ]

        # Governor elections — PM can close
        if sub_phase == Game.SubPhase.GOVERNOR_ELECTIONS:
            pm_faction = cls._find_pm_faction(snapshot)
            if pm_faction:
                return [
                    (
                        pm_faction.id,
                        PendingDecisionDescription.CLOSE_GOVERNOR_ELECTIONS,
                    )
                ]

        # Prosecutions — Censor (PM) can close
        if sub_phase == Game.SubPhase.PROSECUTION:
            pm_faction = cls._find_pm_faction(snapshot)
            if pm_faction:
                return [
                    (
                        pm_faction.id,
                        PendingDecisionDescription.CLOSE_PROSECUTIONS,
                    )
                ]

        # Other business — PM can close the senate
        if sub_phase == Game.SubPhase.OTHER_BUSINESS:
            pm_faction = cls._find_pm_faction(snapshot)
            if pm_faction and not any(
                s.has_status_item(Senator.StatusItem.UNANIMOUSLY_DEFEATED)
                for s in snapshot.senators
            ) and not any(
                f.has_status_item(FactionStatusItem.PLAYED_TRIBUNE)
                for f in snapshot.factions
            ):
                return [
                    (pm_faction.id, PendingDecisionDescription.CLOSE_SENATE)
                ]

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
