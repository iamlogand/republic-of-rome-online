from typing import List, Tuple

from django.conf import settings

from rorapp.classes.faction_status_item import FactionStatusItem
from rorapp.classes.pending_decision_description import PendingDecisionDescription
from rorapp.game_state.game_state_snapshot import GameStateSnapshot
from rorapp.helpers.revolt import declaring_campaign, revolt_available
from rorapp.models import Game
from rorapp.pending_decisions.meta.base import PendingDecisionBase


class RevolutionPendingDecision(PendingDecisionBase):
    PRIORITY = 50

    @classmethod
    def get_decisions(
        cls, snapshot: GameStateSnapshot
    ) -> List[Tuple[int, str]]:
        game = snapshot.game
        if game.phase != Game.Phase.REVOLUTION:
            return []

        sub_phase = game.sub_phase

        # Card trading — all factions not done
        if sub_phase == Game.SubPhase.CARD_TRADING:
            results: List[Tuple[int, str]] = []
            for faction in snapshot.factions:
                if not faction.has_status_item(FactionStatusItem.DONE):
                    results.append(
                        (
                            faction.id,
                            PendingDecisionDescription.FINISH_CARD_TRADING,
                        )
                    )
            return results

        # Revolt declaration — requires civil war feature flag
        if sub_phase == Game.SubPhase.REVOLT_DECLARATION:
            if not settings.FEATURE_FLAGS.get("civil_war"):
                return []
            for faction in snapshot.factions:
                campaign = declaring_campaign(snapshot, faction.id)
                if campaign:
                    if revolt_available(snapshot, campaign):
                        return [
                            (
                                faction.id,
                                PendingDecisionDescription.DECIDE_WHETHER_TO_REVOLT,
                            )
                        ]
                    return [
                        (
                            faction.id,
                            PendingDecisionDescription.LAY_DOWN_COMMAND,
                        )
                    ]

        return []
