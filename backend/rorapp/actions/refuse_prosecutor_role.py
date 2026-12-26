from typing import Any, Dict, Optional, List
from rorapp.actions.meta.base import ActionBase, ExecutionResult
from rorapp.classes.random_resolver import RandomResolver
from rorapp.game_state.game_state_snapshot import GameStateSnapshot
from rorapp.helpers.hot.active_motion import has_active_proposal
from rorapp.helpers.hot.faction_senators import get_faction_senators
from rorapp.helpers.cold.clear_proposal_state import clear_proposal_state
from rorapp.models import AvailableAction, Faction, Game, Motion, Senator, Log


class RefuseProsecutorRoleAction(ActionBase):
    NAME = "Refuse prosecutor role"
    POSITION = 1

    @classmethod
    def is_allowed(
        cls, game_state: GameStateSnapshot, faction_id: int
    ) -> Optional[Faction]:

        faction = game_state.get_faction(faction_id)
        if (
            faction
            and game_state.game.phase == Game.Phase.SENATE
            and game_state.game.sub_phase == Game.SubPhase.PROSECUTION
            and has_active_proposal(game_state.motions)
            and any(
                s for s in get_faction_senators(game_state.senators, faction.id)
                if s.has_status_item(Senator.StatusItem.CONSENT_REQUIRED)
            )
        ):
            return faction
        return None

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
    def execute(
        cls,
        game_id: int,
        faction_id: int,
        snapshot: GameStateSnapshot,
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
