from typing import List, Tuple

from django.conf import settings

from rorapp.classes.pending_decision_description import PendingDecisionDescription
from rorapp.game_state.game_state_snapshot import GameStateSnapshot
from rorapp.helpers.hot.revolt import declaring_campaign, revolt_available
from rorapp.models import Game
from rorapp.pending_decisions.meta.base import PendingDecisionBase


class DecideWhetherToRevoltPendingDecision(PendingDecisionBase):
    PRIORITY = 50

    @classmethod
    def get_decisions(
        cls, snapshot: GameStateSnapshot
    ) -> List[Tuple[int, str]]:
        game = snapshot.game
        if game.phase != Game.Phase.REVOLUTION:
            return []
        if game.sub_phase != Game.SubPhase.REVOLT_DECLARATION:
            return []
        if not settings.FEATURE_FLAGS.get("civil_war"):
            return []

        for faction in snapshot.factions:
            campaign = declaring_campaign(snapshot, faction.id)
            if campaign and revolt_available(snapshot, campaign):
                return [
                    (faction.id, PendingDecisionDescription.DECIDE_WHETHER_TO_REVOLT)
                ]

        return []
