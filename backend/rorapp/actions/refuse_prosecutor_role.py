from typing import Any, Dict, Optional, List
from rorapp.actions.meta.action_base import ActionBase
from rorapp.actions.meta.execution_result import ExecutionResult
from rorapp.classes.pending_decision_description import PendingDecisionDescription
from rorapp.classes.random_resolver import RandomResolver
from rorapp.game_state.game_state_live import GameStateLive
from rorapp.game_state.game_state_snapshot import GameStateSnapshot
from rorapp.helpers.clear_proposal_state import clear_proposal_state
from rorapp.models import AvailableAction, Faction, Game, Motion, Senator, Log


class RefuseProsecutorRoleAction(ActionBase):
    NAME = "Refuse prosecutor role"
    POSITION = 1

    def is_allowed(
        self, game_state: GameStateLive | GameStateSnapshot, faction_id: int
    ) -> Optional[Faction]:

        faction = game_state.get_faction(faction_id)
        if (
            faction
            and game_state.game.phase == Game.Phase.SENATE
            and game_state.game.sub_phase == Game.SubPhase.PROSECUTION
            and not (
                game_state.game.current_proposal is None
                or game_state.game.current_proposal == ""
            )
            and any(
                s
                for s in game_state.senators
                if s.faction
                and s.faction.id == faction.id
                and s.has_status_item(Senator.StatusItem.CONSENT_REQUIRED)
            )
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
        return PendingDecisionDescription.PROSECUTOR_ROLE

    def execute(
        self,
        game_id: int,
        faction_id: int,
        selection: Dict[str, Any],
        random_resolver: RandomResolver,
    ) -> ExecutionResult:

        senators = Senator.objects.filter(game=game_id)

        prosecutor = next(
            (
                s
                for s in senators
                if s.has_status_item(Senator.StatusItem.CONSENT_REQUIRED)
            ),
            None,
        )
        if not prosecutor:
            return ExecutionResult(False)

        Log.create_object(
            game_id,
            f"{prosecutor.display_name} refused the role of prosecutor.",
        )

        # Invalidate the voting motion
        motion = Motion.objects.filter(
            game_id=game_id, status=Motion.Status.VOTING
        ).first()
        if motion:
            motion.status = Motion.Status.INVALIDATED
            motion.save(update_fields=["status"])

        clear_proposal_state(game_id)

        return ExecutionResult(True)
