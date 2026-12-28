from typing import Any, Dict, List, Optional

from rorapp.actions.meta.base import ActionBase, ExecutionResult
from rorapp.actions.helpers.hot.consent_log_text import consent_accept_text
from rorapp.classes.random_resolver import RandomResolver
from rorapp.game_state.game_state_snapshot import GameStateSnapshot
from rorapp.helpers.hot.active_motion import _get_measures
from rorapp.helpers.hot.faction_senators import get_faction_senators
from rorapp.models import AvailableAction, Faction, Game, Log, Measure, Motion, Senator


def _get_pending_consent_measure(
    motions, senators, faction_id: int
) -> Optional[Measure]:
    """Find a measure with a pending consent request for a senator in this faction."""
    faction_senator_ids = {
        s.id for s in senators if s.faction_id == faction_id
    }
    for motion in motions:
        if motion.status != Motion.Status.BUILDING:
            continue
        for measure in _get_measures(motion):
            if (
                measure.consent_requested
                and not measure.consent_granted
                and measure.consent_senator_id in faction_senator_ids
            ):
                return measure
    return None


class AcceptConsentAction(ActionBase):
    NAME = "Accept consent"
    POSITION = 0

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

        # Record this senator as having consented
        consented = list(measure.consented_senator_ids)
        if senator.id not in consented:
            consented.append(senator.id)
        measure.consented_senator_ids = consented
        measure.consent_requested = False
        measure.consent_granted = True
        measure.consent_senator = None
        measure.save(update_fields=[
            "consented_senator_ids", "consent_requested",
            "consent_granted", "consent_senator_id",
        ])

        Log.create_object(
            game_id,
            consent_accept_text(senator.display_name, measure.type),
        )

        return ExecutionResult(True)
