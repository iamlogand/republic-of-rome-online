from typing import Any, Dict, List, Optional

from rorapp.actions.meta.action_base import ActionBase
from rorapp.actions.meta.execution_result import ExecutionResult
from rorapp.classes.pending_decision_description import PendingDecisionDescription
from rorapp.classes.random_resolver import RandomResolver
from rorapp.game_state.game_state_live import GameStateLive
from rorapp.game_state.game_state_snapshot import GameStateSnapshot
from rorapp.helpers.active_motion import get_voting_motion
from rorapp.helpers.clear_proposal_state import clear_proposal_state
from rorapp.models import AvailableAction, Faction, Game, Log, Measure, Senator


class RefuseLandBillSponsorshipAction(ActionBase):
    NAME = "Refuse land bill sponsorship"
    POSITION = 0

    def is_allowed(
        self, game_state: GameStateLive | GameStateSnapshot, faction_id: int
    ) -> Optional[Faction]:
        motion = get_voting_motion(game_state.game)
        has_land_bill = motion is not None and motion.measures.filter(type=Measure.Type.PASS_LAND_BILL).exists()
        if (
            game_state.game.sub_phase != Game.SubPhase.OTHER_BUSINESS
            or not has_land_bill
        ):
            return None
        faction = game_state.get_faction(faction_id)
        if faction and any(
            s
            for s in game_state.senators
            if s.faction
            and s.faction.id == faction.id
            and s.has_status_item(Senator.StatusItem.CONSENT_REQUIRED)
        ):
            return faction
        return None

    def get_schema(
        self, snapshot: GameStateSnapshot, faction_id: int
    ) -> List[AvailableAction]:
        faction = self.is_allowed(snapshot, faction_id)
        if faction:
            return [
                AvailableAction.objects.create(
                    game=snapshot.game,
                    faction=faction,
                    base_name=self.NAME,
                    position=self.POSITION,
                    field_descriptors=[],
                )
            ]
        return []

    def get_pending_decision(
        self, snapshot: GameStateSnapshot, faction_id: int
    ) -> Optional[str]:
        return PendingDecisionDescription.LAND_BILL_SPONSORSHIP

    def execute(
        self,
        game_id: int,
        faction_id: int,
        selection: Dict[str, Any],
        random_resolver: RandomResolver,
    ) -> ExecutionResult:
        game = Game.objects.get(id=game_id)

        # Log only the refusing faction's senator(s), then clean up all CONSENT_REQUIRED
        faction = Faction.objects.get(game=game_id, id=faction_id)
        for senator in faction.senators.all():
            if senator.has_status_item(Senator.StatusItem.CONSENT_REQUIRED):
                Log.create_object(
                    game_id,
                    f"{senator.display_name} declined to sponsor the land bill.",
                )

        for senator in Senator.objects.filter(game=game_id):
            if senator.has_status_item(Senator.StatusItem.CONSENT_REQUIRED):
                senator.remove_status_item(Senator.StatusItem.CONSENT_REQUIRED)
                senator.save()

        game.save()
        clear_proposal_state(game_id)
        return ExecutionResult(True)
