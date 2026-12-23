from typing import List, Tuple

from rorapp.classes.pending_decision_description import PendingDecisionDescription
from rorapp.game_state.game_state_snapshot import GameStateSnapshot
from rorapp.models import Game, Motion
from rorapp.pending_decisions.meta.base import PendingDecisionBase

_BUILDING_DESCRIPTIONS = {
    Game.SubPhase.CONSULAR_ELECTION: PendingDecisionDescription.NOMINATE_CONSULS,
    Game.SubPhase.CENSOR_ELECTION: PendingDecisionDescription.NOMINATE_CENSOR,
    Game.SubPhase.DICTATOR_ELECTION: PendingDecisionDescription.NOMINATE_DICTATOR,
    Game.SubPhase.GOVERNOR_ELECTIONS: PendingDecisionDescription.NOMINATE_GOVERNORS,
    Game.SubPhase.PROSECUTION: PendingDecisionDescription.PROPOSE_PROSECUTION,
    Game.SubPhase.OTHER_BUSINESS: PendingDecisionDescription.RAISE_PROPOSAL,
}


class SenateProposalPendingDecision(PendingDecisionBase):
    PRIORITY = 10

    @classmethod
    def get_decisions(
        cls, snapshot: GameStateSnapshot
    ) -> List[Tuple[int, str]]:
        game = snapshot.game
        if game.phase != Game.Phase.SENATE:
            return []

        motion = Motion.objects.filter(
            game=game,
            status=Motion.Status.BUILDING,
        ).first()
        if not motion:
            return []

        if game.sub_phase is None:
            return []
        description = _BUILDING_DESCRIPTIONS.get(Game.SubPhase(game.sub_phase))
        if not description:
            return []

        return [(motion.owner_id, description)]
