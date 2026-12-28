from typing import Any, Dict, List, Optional

from rorapp.actions.meta.base import ActionBase, ExecutionResult
from rorapp.classes.random_resolver import RandomResolver
from rorapp.game_state.game_state_snapshot import GameStateSnapshot
from rorapp.helpers.cold.active_motion import auto_submit_building_motion
from rorapp.helpers.hot.active_motion import (
    any_faction_called_to_vote,
    faction_is_done_voting,
    has_active_proposal,
    has_pm_submittable_motion,
)
from rorapp.models import AvailableAction, Faction, Game, Senator
from rorapp.models.motion import Motion


class CallFactionToVoteAction(ActionBase):
    NAME = "Call faction to vote"
    POSITION = 0

    @classmethod
    def is_allowed(
        cls, game_state: GameStateSnapshot, faction_id: int
    ) -> Optional[Faction]:

        faction = game_state.get_faction(faction_id)
        if not faction:
            return None
        if game_state.game.phase != Game.Phase.SENATE:
            return None
        if game_state.game.sub_phase == Game.SubPhase.ASSASSINATION_RESOLUTION:
            return None
        if not any(
            s
            for s in game_state.senators
            if s.faction
            and s.faction.id == faction.id
            and s.has_title(Senator.Title.PRESIDING_MAGISTRATE)
        ):
            return None
        if any_faction_called_to_vote(game_state.motions):
            return None
        if not any(
            f
            for f in game_state.factions
            if f.id != faction.id
            and not faction_is_done_voting(game_state.motions, f.id)
        ):
            return None

        has_proposal = has_active_proposal(game_state.motions)
        if has_proposal:
            return faction
        if has_pm_submittable_motion(game_state.motions, faction_id):
            return faction

        return None

    @classmethod
    def get_schema(
        cls, snapshot: GameStateSnapshot, faction: Faction
    ) -> List[AvailableAction]:
        callable_factions = sorted(
            [
                f
                for f in snapshot.factions
                if f.id != faction.id
                and not faction_is_done_voting(snapshot.motions, f.id)
            ],
            key=lambda f: f.position,
        )

        # Create one action per callable faction
        actions = []
        for target_faction in callable_factions:
            action = AvailableAction(
                game=snapshot.game,
                faction=faction,
                base_name=cls.NAME,
                variant_name=f"Call {target_faction.display_name} to vote",
                position=cls.POSITION,
                field_descriptors=[],
                context={"target_faction_id": target_faction.id},
            )
            actions.append(action)

        return actions

    @classmethod
    def execute(
        cls,
        game_id: int,
        faction_id: int,
        snapshot: GameStateSnapshot,
        selection: Dict[str, Any],
        random_resolver: RandomResolver,
    ) -> ExecutionResult:
        success, error = auto_submit_building_motion(
            game_id, faction_id, proposed_via_tribune=False
        )
        if not success:
            return ExecutionResult(False, error)

        # Get target faction from context
        target_faction_id = selection.get("target_faction_id")
        if not target_faction_id:
            return ExecutionResult(False, "No target faction specified")

        # Call faction to vote
        try:
            target_faction_id = int(target_faction_id)
        except (TypeError, ValueError):
            return ExecutionResult(False, "Invalid target faction")
        if not snapshot.get_faction(target_faction_id):
            return ExecutionResult(False, "Unknown faction")
        motion = Motion.objects.get(game_id=game_id, status=Motion.Status.VOTING)
        motion.call_faction_to_vote(target_faction_id)
        motion.save(update_fields=["faction_voting_states"])

        return ExecutionResult(True)
