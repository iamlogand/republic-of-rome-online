from typing import Any, Dict, Optional, List
from rorapp.actions.meta.action_base import ActionBase
from rorapp.actions.meta.execution_result import ExecutionResult
from rorapp.classes.pending_decision_description import PendingDecisionDescription
from rorapp.classes.random_resolver import RandomResolver
from rorapp.classes.faction_status_item import FactionStatusItem
from rorapp.game_state.game_state_live import GameStateLive
from rorapp.game_state.game_state_snapshot import GameStateSnapshot
from rorapp.helpers.active_motion import get_voting_motion, has_active_proposal
from rorapp.helpers.senate_voting import faction_senators_attending_senate
from rorapp.helpers.submit_motion_helper import (
    auto_submit_pm_motion,
    has_pm_submittable_motion,
)
from rorapp.models import AvailableAction, Faction, Game, Measure, Senator, Log


class AbstainAction(ActionBase):
    NAME = "Abstain"
    POSITION = 3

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

        has_proposal = has_active_proposal(game_state.game)
        is_pm = any(
            s
            for s in game_state.senators
            if s.faction
            and s.faction.id == faction.id
            and s.has_title(Senator.Title.PRESIDING_MAGISTRATE)
        )
        no_one_called = not any(
            f
            for f in game_state.factions
            if f.has_status_item(FactionStatusItem.CALLED_TO_VOTE)
        )

        # §1.09.14: abstaining is not allowed during the passage or repeal
        # of a land bill
        if has_proposal:
            motion = get_voting_motion(game_state.game)
            if motion and motion.measures.filter(
                type__in=[Measure.Type.PASS_LAND_BILL, Measure.Type.REPEAL_LAND_BILL]
            ).exists():
                return None

        if has_proposal and faction.has_status_item(FactionStatusItem.CALLED_TO_VOTE):
            return faction

        if (
            has_proposal
            and is_pm
            and not faction.has_status_item(FactionStatusItem.DONE)
            and no_one_called
        ):
            return faction

        if (
            not has_proposal
            and is_pm
            and not faction.has_status_item(FactionStatusItem.DONE)
            and no_one_called
            and has_pm_submittable_motion(game_state, faction_id)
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
        return PendingDecisionDescription.CAST_VOTE

    def execute(
        self,
        game_id: int,
        faction_id: int,
        selection: Dict[str, Any],
        random_resolver: RandomResolver,
    ) -> ExecutionResult:

        game = Game.objects.get(id=game_id)
        if not has_active_proposal(game):
            if not auto_submit_pm_motion(game_id, faction_id):
                return ExecutionResult(False, "No proposal on the floor")

        faction = Faction.objects.get(game=game_id, id=faction_id)
        faction.remove_status_item(FactionStatusItem.CALLED_TO_VOTE)
        faction.add_status_item(FactionStatusItem.DONE)
        faction.save()

        game = Game.objects.get(id=game_id)
        motion = get_voting_motion(game)

        senators = faction_senators_attending_senate(game_id, faction)
        for senator in senators:
            senator.add_status_item(Senator.StatusItem.ABSTAINED)
        Senator.objects.bulk_update(senators, ["status_items"])

        if motion:
            motion.faction_abstain(faction.id, [s.id for s in senators])
            motion.save(update_fields=["senator_votes", "faction_voting_states"])

        Log.create_object(
            game_id,
            f"Senators in {faction.display_name} abstained.",
        )

        return ExecutionResult(True)
