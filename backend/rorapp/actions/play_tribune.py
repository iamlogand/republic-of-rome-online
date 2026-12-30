from typing import Any, Dict, List, Optional

from django.db import transaction

from rorapp.actions.helpers.cold.senate_proposal import any_proposal_available
from rorapp.actions.helpers.cold.tribune import (
    faction_has_tribune,
    spend_tribune,
    transfer_draft,
)
from rorapp.actions.meta.base import ActionBase, ExecutionResult
from rorapp.classes.faction_status_item import FactionStatusItem
from rorapp.classes.random_resolver import RandomResolver
from rorapp.game_state.game_state_snapshot import GameStateSnapshot
from rorapp.helpers.hot.active_motion import (
    compute_motion_description,
    get_interruptible_motion,
    unsubmitted_tribune_owner_ids,
)
from rorapp.models import AvailableAction, Faction, Game, Log, Motion, Senator


class PlayTribuneAction(ActionBase):
    NAME = "Propose with tribune"
    POSITION = 101

    @classmethod
    def is_allowed(
        cls, game_state: GameStateSnapshot, faction_id: int
    ) -> Optional[Faction]:

        faction = game_state.get_faction(faction_id)
        if not faction:
            return None

        if game_state.game.phase != Game.Phase.SENATE:
            return None

        allowed_sub_phases = {
            Game.SubPhase.CONSULAR_ELECTION,
            Game.SubPhase.CENSOR_ELECTION,
            Game.SubPhase.DICTATOR_ELECTION,
            Game.SubPhase.GOVERNOR_ELECTIONS,
            Game.SubPhase.OTHER_BUSINESS,
            Game.SubPhase.ADJOURNMENT,
        }
        if game_state.game.sub_phase not in allowed_sub_phases:
            return None

        if (
            game_state.game.sub_phase == Game.SubPhase.ADJOURNMENT
            and not faction.has_status_item(FactionStatusItem.AWAITING_DECISION)
        ):
            return None

        if faction_id in unsubmitted_tribune_owner_ids(game_state.motions):
            return None

        if not faction_has_tribune(faction, game_state.senators):
            return None

        if any(
            s.has_status_item(Senator.StatusItem.UNANIMOUSLY_DEFEATED)
            for s in game_state.senators
        ):
            return None

        if not any_proposal_available(game_state):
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

        if faction_id in unsubmitted_tribune_owner_ids(snapshot.motions):
            return ExecutionResult(
                False, "Your faction already has an unsubmitted tribune."
            )

        faction = Faction.objects.get(game=game_id, id=faction_id)
        senators = list(Senator.objects.filter(game=game_id, faction=faction_id))

        if not faction_has_tribune(faction, senators):
            return ExecutionResult(False, "No tribune available.")

        draft = (
            Motion.objects.select_for_update()
            .filter(
                game_id=game_id, turn=snapshot.game.turn, status=Motion.Status.BUILDING
            )
            .first()
        )
        interrupted = get_interruptible_motion(
            snapshot.motions, snapshot.senators, faction_id
        )
        provider = spend_tribune(game_id, faction_id)
        if draft and not draft.proposed_via_tribune:
            transfer_draft(draft, faction, via_tribune=True)
            message = "played a tribune to take over the current motion."
        else:
            Motion.objects.create(
                game_id=game_id,
                turn=snapshot.game.turn,
                status=Motion.Status.PENDING,
                owner=faction,
                proposed_via_tribune=True,
            )
            if interrupted:
                interrupted.status = Motion.Status.INTERRUPTED
                interrupted.save(update_fields=["status"])
                description = compute_motion_description(interrupted)
                message = f"played a tribune to suspend the vote on the motion: {description}."
            elif snapshot.game.sub_phase == Game.SubPhase.ADJOURNMENT:
                message = "played a tribune, forcing the Senate to remain open."
            else:
                message = "played a tribune to queue a motion."

        if provider is not None:
            message += f" This used {provider.display_name}'s free tribune."
        Log.create_object(game_id, f"{faction.display_name} {message}")
        return ExecutionResult(True)
