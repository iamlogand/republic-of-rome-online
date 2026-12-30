from typing import List, Tuple

from rorapp.classes.pending_decision_description import PendingDecisionDescription
from rorapp.game_state.game_state_snapshot import GameStateSnapshot
from rorapp.helpers.hot.campaign_properties import is_rebel_army
from rorapp.models import Game
from rorapp.pending_decisions.meta.base import PendingDecisionBase


class ChooseWarToAttackPendingDecision(PendingDecisionBase):
    PRIORITY = 50

    @classmethod
    def get_decisions(
        cls, snapshot: GameStateSnapshot
    ) -> List[Tuple[int, str]]:
        game = snapshot.game
        if game.phase != Game.Phase.COMBAT:
            return []
        if game.sub_phase != Game.SubPhase.REBEL_END_GAME:
            return []

        for campaign in snapshot.campaigns:
            if (
                is_rebel_army(campaign)
                and campaign.commander
                and campaign.commander.faction_id
            ):
                return [
                    (
                        campaign.commander.faction_id,
                        PendingDecisionDescription.CHOOSE_WAR_TO_ATTACK,
                    )
                ]

        return []
