from typing import Any, Dict, List, Optional

from rorapp.actions.meta.base import ActionBase, ExecutionResult
from rorapp.actions.accept_consent import _get_pending_consent_measure
from rorapp.actions.helpers.hot.consent_log_text import consent_refuse_text
from rorapp.classes.random_resolver import RandomResolver
from rorapp.game_state.game_state_snapshot import GameStateSnapshot
from rorapp.models import AvailableAction, Faction, Game, Log, Measure, Motion, Senator


class RefuseConsentAction(ActionBase):
    NAME = "Refuse consent"
    POSITION = 1

    @classmethod
    def is_allowed(
        cls, game_state: GameStateSnapshot, faction_id: int
    ) -> Optional[Faction]:
        if game_state.game.phase != Game.Phase.SENATE:
            return None

        faction = game_state.get_faction(faction_id)
        if not faction:
            return None

        measure = _get_pending_consent_measure(
            game_state.motions, game_state.senators, faction_id
        )
        if measure:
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
        # Find the measure with pending consent for this faction
        faction_senator_ids = set(
            Senator.objects.filter(game=game_id, faction_id=faction_id)
            .values_list("id", flat=True)
        )

        measure = Measure.objects.filter(
            motion__game=game_id,
            motion__status=Motion.Status.BUILDING,
            consent_requested=True,
            consent_granted=False,
            consent_senator_id__in=faction_senator_ids,
        ).select_related("consent_senator").first()

        if not measure or not measure.consent_senator:
            return ExecutionResult(False, "No pending consent request found.")

        senator = measure.consent_senator

        # Reset consent state - builder can re-request
        measure.consent_requested = False
        measure.consent_granted = False
        measure.save(update_fields=["consent_requested", "consent_granted"])

        Log.create_object(
            game_id,
            consent_refuse_text(senator.display_name, measure.type),
        )

        return ExecutionResult(True)
