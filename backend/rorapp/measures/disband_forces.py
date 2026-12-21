from __future__ import annotations

from typing import List, Tuple, TYPE_CHECKING

from rorapp.game_state.game_state_projection import GameStateProjection
from rorapp.game_state.game_state_snapshot import GameStateSnapshot
from rorapp.game_state.persist_projection import persist_projection
from rorapp.helpers.proposal_available import disbanding_forces_proposal_available
from rorapp.helpers.unit_lists import unit_list_to_string
from rorapp.measures.meta.measure_base import GroupType, MeasureBase, ParameterSchema
from rorapp.models import Fleet, Game, Legion

if TYPE_CHECKING:
    from rorapp.models import Measure


class DisbandForcesMeasure(MeasureBase):
    group_type = GroupType.RECRUITMENT

    class parameter_schema(ParameterSchema):
        legion_ids: list[int] | None = None
        fleet_ids: list[int] | None = None

    @classmethod
    def is_available(cls, projection: GameStateProjection) -> Tuple[bool, List[str]]:
        reasons = []
        if projection.game.sub_phase != Game.SubPhase.OTHER_BUSINESS:
            reasons.append("Only available during other business")
        if not disbanding_forces_proposal_available(projection):
            reasons.append("No reserve forces available to disband")
        return len(reasons) == 0, reasons

    @classmethod
    def get_options(cls, projection: GameStateProjection) -> dict:
        disbandable_legions = sorted(
            [
                l
                for l in projection.legions
                if l.campaign_id is None and not l.recently_raised
            ],
            key=lambda l: l.number,
        )
        disbandable_fleets = sorted(
            [
                f
                for f in projection.fleets
                if f.campaign_id is None and not f.recently_raised
            ],
            key=lambda f: f.number,
        )
        return {
            "legion_ids": [
                {"id": l.id, "object_class": "legion"} for l in disbandable_legions
            ],
            "fleet_ids": [
                {"id": f.id, "object_class": "fleet"} for f in disbandable_fleets
            ],
        }

    @classmethod
    def sanitize(cls, options: dict, parameters: dict) -> dict:
        sanitized = dict(parameters)
        valid_legion_ids = {o["id"] for o in options.get("legion_ids", [])}
        valid_fleet_ids = {o["id"] for o in options.get("fleet_ids", [])}
        if sanitized.get("legion_ids"):
            sanitized["legion_ids"] = [
                lid for lid in sanitized["legion_ids"] if lid in valid_legion_ids
            ]
        if sanitized.get("fleet_ids"):
            sanitized["fleet_ids"] = [
                fid for fid in sanitized["fleet_ids"] if fid in valid_fleet_ids
            ]
        return sanitized

    @classmethod
    def validate(cls, projection: GameStateProjection, parameters: dict) -> List[str]:
        errors = []
        options = cls.get_options(projection)
        valid_legion_ids = {o["id"] for o in options.get("legion_ids", [])}
        valid_fleet_ids = {o["id"] for o in options.get("fleet_ids", [])}

        legion_ids = parameters.get("legion_ids") or []
        fleet_ids = parameters.get("fleet_ids") or []

        if not legion_ids and not fleet_ids:
            errors.append("At least one legion or fleet must be selected")
            return errors

        for lid in legion_ids:
            if lid not in valid_legion_ids:
                errors.append(f"Legion {lid} is not available for disbanding")
        for fid in fleet_ids:
            if fid not in valid_fleet_ids:
                errors.append(f"Fleet {fid} is not available for disbanding")

        if not errors:
            legions = sorted(
                [l for l in projection.legions if l.id in legion_ids],
                key=lambda l: l.number,
            )
            fleets = sorted(
                [f for f in projection.fleets if f.id in fleet_ids],
                key=lambda f: f.number,
            )
            description = f"Disband {unit_list_to_string(list(legions), list(fleets))}"
            if projection.has_defeated_proposal(description):
                errors.append("This proposal was previously rejected.")

        return errors

    @classmethod
    def get_description(cls, game_id: int, parameters: dict) -> str:
        legion_ids = parameters.get("legion_ids") or []
        fleet_ids = parameters.get("fleet_ids") or []
        legions = sorted(
            Legion.objects.filter(id__in=legion_ids), key=lambda l: l.number
        )
        fleets = sorted(
            Fleet.objects.filter(id__in=fleet_ids), key=lambda f: f.number
        )
        return f"Disband {unit_list_to_string(list(legions), list(fleets))}"

    @classmethod
    def get_named_senator_ids(cls, parameters: dict) -> List[int]:
        return []

    @classmethod
    def project(cls, projection: GameStateProjection, parameters: dict) -> None:
        legion_ids = set(parameters.get("legion_ids") or [])
        fleet_ids = set(parameters.get("fleet_ids") or [])

        disbanded_legions = [l for l in projection.legions if l.id in legion_ids]
        disbanded_fleets = [f for f in projection.fleets if f.id in fleet_ids]

        for legion in disbanded_legions:
            projection.disbanded_legion_numbers.append(legion.number)
        for fleet in disbanded_fleets:
            projection.disbanded_fleet_numbers.append(fleet.number)

        projection.legions = [l for l in projection.legions if l.id not in legion_ids]
        projection.fleets = [f for f in projection.fleets if f.id not in fleet_ids]

        units_text = unit_list_to_string(
            sorted(disbanded_legions, key=lambda l: l.number),
            sorted(disbanded_fleets, key=lambda f: f.number),
        )
        projection.log_messages.append(f"The State disbanded {units_text}.")

    @classmethod
    def execute(
        cls, game_id: int, parameters: dict, measure: "Measure | None" = None
    ) -> None:
        # Store disbanded unit numbers in measure parameters before deletion,
        # so they can be queried later without the Game field.
        legion_ids = set(parameters.get("legion_ids") or [])
        fleet_ids = set(parameters.get("fleet_ids") or [])
        legion_numbers = sorted(
            Legion.objects.filter(id__in=legion_ids).values_list("number", flat=True)
        )
        fleet_numbers = sorted(
            Fleet.objects.filter(id__in=fleet_ids).values_list("number", flat=True)
        )
        if measure is not None:
            measure.parameters = {
                **parameters,
                "disbanded_legion_numbers": legion_numbers,
                "disbanded_fleet_numbers": fleet_numbers,
            }
            measure.save(update_fields=["parameters"])

        # project + persist first (for log messages), then delete the units
        # since persist_projection can't delete objects from the DB.
        snapshot = GameStateSnapshot(game_id)
        projection = GameStateProjection(snapshot)
        cls.project(projection, parameters)
        persist_projection(projection)

        Legion.objects.filter(id__in=legion_ids).delete()
        Fleet.objects.filter(id__in=fleet_ids).delete()
