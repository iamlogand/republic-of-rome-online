from typing import Any, Dict, List, Optional

from rorapp.actions.meta.action_base import ActionBase
from rorapp.actions.meta.execution_result import ExecutionResult
from rorapp.classes.pending_decision_description import PendingDecisionDescription
from rorapp.classes.random_resolver import RandomResolver
from rorapp.game_state.game_state_live import GameStateLive
from rorapp.game_state.game_state_snapshot import GameStateSnapshot
from rorapp.helpers.active_motion import has_active_proposal
from rorapp.helpers.submit_motion_helper import submit_motion_for_voting
from rorapp.models import AvailableAction, Faction, Game, Motion


class SubmitMotionAction(ActionBase):
    NAME = "Submit motion"
    POSITION = 0

    def _get_building_tribune_motion(
        self, game_state: GameStateLive | GameStateSnapshot, faction_id: int
    ) -> Optional[Motion]:
        motion = Motion.objects.filter(
            game=game_state.game,
            status=Motion.Status.BUILDING,
            owner_id=faction_id,
            proposed_via_tribune=True,
        ).first()
        if not motion:
            return None

        measures = list(motion.measures.order_by("position"))
        if not measures:
            return None

        if any(m.validation_errors for m in measures):
            return None

        return motion

    def is_allowed(
        self, game_state: GameStateLive | GameStateSnapshot, faction_id: int
    ) -> Optional[Faction]:
        faction = game_state.get_faction(faction_id)
        if not faction:
            return None

        if game_state.game.phase != Game.Phase.SENATE:
            return None

        if game_state.game.sub_phase in (
            Game.SubPhase.START,
            Game.SubPhase.END,
            Game.SubPhase.ASSASSINATION_RESOLUTION,
        ):
            return None

        if has_active_proposal(game_state.game):
            return None

        if not self._get_building_tribune_motion(game_state, faction_id):
            return None

        return faction

    def get_schema(
        self, snapshot: GameStateSnapshot, faction_id: int
    ) -> List[AvailableAction]:
        faction = self.is_allowed(snapshot, faction_id)
        if not faction:
            return []

        return [
            AvailableAction.objects.create(
                game=snapshot.game,
                faction=faction,
                base_name=self.NAME,
                position=self.POSITION,
                field_descriptors=[],
            )
        ]

    def get_pending_decision(
        self, snapshot: GameStateSnapshot, faction_id: int
    ) -> Optional[str]:
        return PendingDecisionDescription.RAISE_PROPOSAL

    def execute(
        self,
        game_id: int,
        faction_id: int,
        selection: Dict[str, Any],
        random_resolver: RandomResolver,
    ) -> ExecutionResult:
        game = Game.objects.get(id=game_id)
        faction = Faction.objects.get(game=game_id, id=faction_id)

        motion = Motion.objects.filter(
            game=game,
            status=Motion.Status.BUILDING,
            owner_id=faction_id,
            proposed_via_tribune=True,
        ).first()
        if not motion:
            return ExecutionResult(False, "No tribune motion to submit")

        success, error = submit_motion_for_voting(game_id, motion, faction)
        if not success:
            return ExecutionResult(False, error)

        return ExecutionResult(True)
