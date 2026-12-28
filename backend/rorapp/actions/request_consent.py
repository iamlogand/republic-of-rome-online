from typing import Any, Dict, List, Optional

from rorapp.actions.meta.base import ActionBase, ExecutionResult
from rorapp.actions.helpers.hot.consent_log_text import consent_request_text
from rorapp.actions.helpers.hot.senator_options import senator_option
from rorapp.classes.random_resolver import RandomResolver
from rorapp.game_state.game_state_snapshot import GameStateSnapshot
from rorapp.helpers.hot.active_motion import _get_measures
from rorapp.models import AvailableAction, Faction, Game, Log, Measure, Motion, Senator


class RequestConsentAction(ActionBase):
    NAME = "Request consent"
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

        # Find the building motion owned by this faction
        motion = next(
            (
                m
                for m in game_state.motions
                if m.status == Motion.Status.BUILDING and m.owner_id == faction_id
            ),
            None,
        )
        if not motion:
            return None

        measures = _get_measures(motion)

        # Don't allow if any consent request is already pending
        if any(m.consent_requested and not m.consent_granted for m in measures):
            return None

        # Allow if any measure needs consent but hasn't been granted
        if any(m.consent_required and not m.consent_granted for m in measures):
            return faction

        return None

    @classmethod
    def get_schema(
        cls, snapshot: GameStateSnapshot, faction: Faction
    ) -> List[AvailableAction]:
        motion = next(
            (
                m
                for m in snapshot.motions
                if m.status == Motion.Status.BUILDING and m.owner_id == faction.id
            ),
            None,
        )
        if not motion:
            return []

        measures = _get_measures(motion)

        # Collect senators needing consent (from measures with consent_required
        # but not yet granted, and with a consent_senator set)
        senator_ids = set()
        for m in measures:
            if m.consent_required and not m.consent_granted and m.consent_senator_id:
                senator_ids.add(m.consent_senator_id)

        if not senator_ids:
            return []

        senators = [
            s for s in snapshot.senators if s.id in senator_ids
        ]
        senators.sort(key=lambda s: s.family_name)

        return [
            AvailableAction(
                game=snapshot.game,
                faction=faction,
                base_name=cls.NAME,
                position=cls.POSITION,
                field_descriptors=[
                    {
                        "type": "select",
                        "name": "Senator",
                        "options": [senator_option(s) for s in senators],
                    }
                ],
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
        senator_id = selection.get("Senator")
        if not senator_id:
            return ExecutionResult(False, "No senator selected.")

        senator = Senator.objects.filter(game=game_id, id=senator_id).first()
        if not senator:
            return ExecutionResult(False, "Senator not found.")

        motion = Motion.objects.filter(
            game=game_id, status=Motion.Status.BUILDING, owner_id=faction_id
        ).first()
        if not motion:
            return ExecutionResult(False, "No building motion found.")

        # Find the first measure requiring consent from this senator
        measure = Measure.objects.filter(
            motion=motion,
            consent_required=True,
            consent_granted=False,
            consent_requested=False,
            consent_senator_id=senator_id,
        ).order_by("position").first()

        if not measure:
            return ExecutionResult(False, "No measure requires consent from this senator.")

        measure.consent_requested = True
        measure.save(update_fields=["consent_requested"])

        Log.create_object(
            game_id,
            consent_request_text(senator.display_name, measure.type),
        )

        return ExecutionResult(True)
