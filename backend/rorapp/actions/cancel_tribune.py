from typing import Any, Dict, List, Optional

from django.db import transaction

from rorapp.actions.helpers.cold.tribune import transfer_draft
from rorapp.actions.meta.base import ActionBase, ExecutionResult
from rorapp.classes.random_resolver import RandomResolver
from rorapp.game_state.game_state_snapshot import GameStateSnapshot
from rorapp.helpers.hot.active_motion import (
    get_interrupted_motion,
    get_pending_motion,
    has_active_proposal,
    unsubmitted_tribune_owner_ids,
)
from rorapp.helpers.hot.presiding_magistrate import find_presiding_magistrate_faction
from rorapp.models import AvailableAction, Faction, Log, Motion


class CancelTribuneAction(ActionBase):
    NAME = "Cancel Tribune"
    POSITION = 101

    @classmethod
    def is_allowed(
        cls, game_state: GameStateSnapshot, faction_id: int
    ) -> Optional[Faction]:

        faction = game_state.get_faction(faction_id)
        if not faction:
            return None

        if faction_id not in unsubmitted_tribune_owner_ids(game_state.motions):
            return None

        if has_active_proposal(game_state.motions):
            return None

        return faction

    @classmethod
    def get_schema(
        cls, snapshot: GameStateSnapshot, faction: Faction
    ) -> List[AvailableAction]:

        return [
            AvailableAction(
                game=snapshot.game,
                faction=faction,
                base_name=cls.NAME,
                position=cls.POSITION,
                field_descriptors=[],
            )
        ]

    @classmethod
    @transaction.atomic
    def execute(
        cls,
        game_id: int,
        faction_id: int,
        snapshot: GameStateSnapshot,
        selection: Dict[str, Any],
        random_resolver: RandomResolver,
    ) -> ExecutionResult:

        faction = cls.is_allowed(snapshot, faction_id)
        if not faction:
            return ExecutionResult(False, "No cancellable Tribune.")
        motion = Motion.objects.select_for_update().get(
            game_id=game_id,
            turn=snapshot.game.turn,
            owner=faction,
            proposed_via_tribune=True,
            status__in=[Motion.Status.PENDING, Motion.Status.BUILDING],
        )
        # Removing a draft with a waiting successor lets CreateMotionEffect
        # promote the reservation on this tick instead of returning control to the PM.
        # Likewise an interrupted vote resumes.
        if get_pending_motion(snapshot.motions) or get_interrupted_motion(
            snapshot.motions
        ):
            motion.delete()
        else:
            pm = find_presiding_magistrate_faction(snapshot)
            if not pm:
                return ExecutionResult(False, "No Presiding Magistrate.")
            transfer_draft(motion, pm, via_tribune=False)

        Log.create_object(game_id, f"{faction.display_name} cancelled their Tribune.")
        return ExecutionResult(True)
