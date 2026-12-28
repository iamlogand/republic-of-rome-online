from typing import List, Tuple

from rorapp.classes.pending_decision_description import PendingDecisionDescription
from rorapp.game_state.game_state_snapshot import GameStateSnapshot
from rorapp.helpers.hot.active_motion import _get_measures
from rorapp.models import Game, Measure, Motion
from rorapp.pending_decisions.meta.base import PendingDecisionBase


class MeasureConsentPendingDecision(PendingDecisionBase):
    PRIORITY = 0

    @classmethod
    def get_decisions(
        cls, snapshot: GameStateSnapshot
    ) -> List[Tuple[int, str]]:
        if snapshot.game.phase != Game.Phase.SENATE:
            return []

        # Check building motions for pending consent requests
        for motion in snapshot.motions:
            if motion.status != Motion.Status.BUILDING:
                continue
            for measure in _get_measures(motion):
                if (
                    measure.consent_requested
                    and not measure.consent_granted
                    and measure.consent_senator_id
                ):
                    # Find the faction of the consent senator
                    senator = next(
                        (s for s in snapshot.senators if s.id == measure.consent_senator_id),
                        None,
                    )
                    if senator and senator.faction_id:
                        return [
                            (senator.faction_id, PendingDecisionDescription.MEASURE_CONSENT)
                        ]

        # Check building motions where the owner needs to request consent
        for motion in snapshot.motions:
            if motion.status != Motion.Status.BUILDING:
                continue
            measures = _get_measures(motion)
            has_unrequested = any(
                m.consent_required and not m.consent_granted and not m.consent_requested
                for m in measures
            )
            has_pending = any(
                m.consent_requested and not m.consent_granted
                for m in measures
            )
            if has_unrequested and not has_pending:
                return [
                    (motion.owner_id, PendingDecisionDescription.REQUEST_CONSENT)
                ]

        return []
