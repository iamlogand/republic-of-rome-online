from typing import Any, Dict, List, Optional
from rorapp.actions.meta.action_base import ActionBase
from rorapp.actions.meta.execution_result import ExecutionResult
from rorapp.classes.pending_decision_description import PendingDecisionDescription
from rorapp.classes.random_resolver import RandomResolver
from rorapp.classes.faction_status_item import FactionStatusItem
from rorapp.game_state.game_state_live import GameStateLive
from rorapp.game_state.game_state_snapshot import GameStateSnapshot
from rorapp.helpers.submit_motion_helper import (
    auto_submit_pm_motion,
    has_pm_submittable_motion,
)
from rorapp.models import AvailableAction, Faction, Game, Senator


class CallFactionToVoteAction(ActionBase):
    NAME = "Call faction to vote"
    POSITION = 0

    def is_allowed(
        self, game_state: GameStateLive | GameStateSnapshot, faction_id: int
    ) -> Optional[Faction]:

        faction = game_state.get_faction(faction_id)
        if not faction:
            return None
        if game_state.game.phase != Game.Phase.SENATE:
            return None
        if game_state.game.sub_phase == Game.SubPhase.ASSASSINATION_RESOLUTION:
            return None
        if any(
            s
            for s in game_state.senators
            if s.has_status_item(Senator.StatusItem.CONSENT_REQUIRED)
        ):
            return None
        if not any(
            s
            for s in game_state.senators
            if s.faction
            and s.faction.id == faction.id
            and s.has_title(Senator.Title.PRESIDING_MAGISTRATE)
        ):
            return None
        if any(
            f
            for f in game_state.factions
            if f.has_status_item(FactionStatusItem.CALLED_TO_VOTE)
        ):
            return None
        if not any(
            f
            for f in game_state.factions
            if f.id != faction.id and not f.has_status_item(FactionStatusItem.DONE)
        ):
            return None

        has_proposal = not (
            game_state.game.current_proposal is None
            or game_state.game.current_proposal == ""
        )
        if has_proposal:
            return faction
        if has_pm_submittable_motion(game_state, faction_id):
            return faction

        return None

    def get_schema(
        self, snapshot: GameStateSnapshot, faction_id: int
    ) -> List[AvailableAction]:

        faction = self.is_allowed(snapshot, faction_id)
        if not faction:
            return []

        callable_factions = sorted(
            [
                f
                for f in snapshot.factions
                if f.id != faction.id and not f.has_status_item(FactionStatusItem.DONE)
            ],
            key=lambda f: f.position,
        )

        # Create one action per callable faction
        actions = []
        for target_faction in callable_factions:
            action = AvailableAction.objects.create(
                game=snapshot.game,
                faction=faction,
                base_name=self.NAME,
                variant_name=f"Call {target_faction.display_name} to vote",
                position=self.POSITION,
                field_descriptors=[],
                context={"target_faction_id": target_faction.id},
            )
            actions.append(action)

        return actions

    def get_pending_decision(
        self, snapshot: GameStateSnapshot, faction_id: int
    ) -> Optional[str]:
        return PendingDecisionDescription.CALL_FACTION_TO_VOTE

    def execute(
        self,
        game_id: int,
        faction_id: int,
        selection: Dict[str, Any],
        random_resolver: RandomResolver,
    ) -> ExecutionResult:

        game = Game.objects.get(id=game_id)
        if not game.current_proposal:
            if not auto_submit_pm_motion(game_id, faction_id):
                return ExecutionResult(False, "No proposal on the floor")

        # Get target faction from context
        target_faction_id = selection.get("target_faction_id")
        if not target_faction_id:
            return ExecutionResult(False, "No target faction specified")

        # Call faction to vote
        selected_faction = Faction.objects.get(game=game_id, id=target_faction_id)
        selected_faction.add_status_item(FactionStatusItem.CALLED_TO_VOTE)
        selected_faction.save()

        return ExecutionResult(True)
