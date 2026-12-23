from typing import List, Tuple

from rorapp.classes.pending_decision_description import PendingDecisionDescription
from rorapp.game_state.game_state_snapshot import GameStateSnapshot
from rorapp.helpers.active_motion import get_voting_motion
from rorapp.models import Game, Measure, Senator
from rorapp.pending_decisions.meta.base import PendingDecisionBase


class SenateConsentPendingDecision(PendingDecisionBase):
    PRIORITY = 0

    @classmethod
    def get_decisions(
        cls, snapshot: GameStateSnapshot
    ) -> List[Tuple[int, str]]:
        if snapshot.game.phase != Game.Phase.SENATE:
            return []

        consent_senators = [
            s
            for s in snapshot.senators
            if s.has_status_item(Senator.StatusItem.CONSENT_REQUIRED)
            and s.faction_id is not None
        ]
        if not consent_senators:
            return []

        description = cls._determine_consent_type(snapshot)

        faction_ids: set[int] = set()
        for senator in consent_senators:
            if senator.faction_id is not None:
                faction_ids.add(senator.faction_id)

        return [(fid, description) for fid in faction_ids]

    @staticmethod
    def _determine_consent_type(
        snapshot: GameStateSnapshot,
    ) -> str:
        motion = get_voting_motion(snapshot.game)

        if motion and motion.measures.filter(
            type=Measure.Type.ELECT_GOVERNOR
        ).exists():
            return PendingDecisionDescription.GOVERNORSHIP

        if snapshot.game.sub_phase == Game.SubPhase.PROSECUTION:
            return PendingDecisionDescription.PROSECUTOR_ROLE

        if motion and motion.measures.filter(
            type=Measure.Type.PASS_LAND_BILL
        ).exists():
            return PendingDecisionDescription.LAND_BILL_SPONSORSHIP

        return PendingDecisionDescription.RISKY_COMMAND
