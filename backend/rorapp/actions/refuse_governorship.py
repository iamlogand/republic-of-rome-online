from typing import Any, Dict, List, Optional

from rorapp.actions.meta.base import ActionBase
from rorapp.actions.meta.execution_result import ExecutionResult
from rorapp.classes.random_resolver import RandomResolver
from rorapp.game_state.game_state_live import GameStateLive
from rorapp.game_state.game_state_snapshot import GameStateSnapshot
from rorapp.helpers.active_motion import get_voting_motion
from rorapp.helpers.clear_proposal_state import clear_proposal_state
from rorapp.helpers.text import format_list
from rorapp.models import AvailableAction, Faction, Log, Measure, Senator


class RefuseGovernorshipAction(ActionBase):
    NAME = "Refuse governorship"
    POSITION = 0

    @classmethod
    def is_allowed(
        cls, game_state: GameStateLive | GameStateSnapshot, faction_id: int
    ) -> Optional[Faction]:
        faction = game_state.get_faction(faction_id)
        if not faction:
            return None
        motion = get_voting_motion(game_state.game)
        has_governor_election = motion is not None and motion.measures.filter(type=Measure.Type.ELECT_GOVERNOR).exists()
        if has_governor_election and any(
            s
            for s in game_state.senators
            if s.faction_id == faction_id
            and s.has_status_item(Senator.StatusItem.CONSENT_REQUIRED)
        ):
            return faction
        return None

    @classmethod
    def get_schema(
        cls, snapshot: GameStateSnapshot, faction_id: int
    ) -> List[AvailableAction]:
        faction = cls.is_allowed(snapshot, faction_id)
        if not faction:
            return []
        return [
            AvailableAction.objects.create(
                game=snapshot.game,
                faction=faction,
                base_name=cls.NAME,
                position=cls.POSITION,
                field_descriptors=[],
            )
        ]


    @classmethod
    def execute(
        cls,
        game_id: int,
        faction_id: int,
        selection: Dict[str, Any],
        random_resolver: RandomResolver,
    ) -> ExecutionResult:
        faction = Faction.objects.get(game=game_id, id=faction_id)
        refused = [
            senator
            for senator in faction.senators.all()
            if senator.has_status_item(Senator.StatusItem.CONSENT_REQUIRED)
        ]
        if not refused:
            return ExecutionResult(False, "No senator has been asked to consent.")

        Log.create_object(
            game_id,
            f"{format_list([s.display_name for s in refused])} refused to govern again.",
        )
        # A refusal withdraws the motion rather than defeating it, as a refused
        # risky command does (1.09.643)
        clear_proposal_state(game_id)
        return ExecutionResult(True)
