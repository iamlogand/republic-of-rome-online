from typing import List, Tuple

from rorapp.game_state.game_state_projection import GameStateProjection
from rorapp.measures.helpers.hot.force_options import (
    get_force_options_with_availability,
    get_war_name_for_campaign,
)
from rorapp.helpers.cold.proposal_available import disbanding_forces_proposal_available
from rorapp.helpers.cold.unit_lists import unit_list_to_string
from rorapp.measures.meta.base import GroupType, MeasureBase, ParameterSchema
import rorapp.measures.meta.measure_available_reasons as R
import rorapp.measures.meta.measure_validate_reasons as V
from rorapp.models import Fleet, Game, Legion


class DisbandForcesMeasure(MeasureBase):
    GROUP_TYPE = GroupType.RECRUITMENT

    class PARAMETER_SCHEMA(ParameterSchema):
        legion_ids: list[int] | None = None
        fleet_ids: list[int] | None = None

    @classmethod
    def is_available(cls, projection: GameStateProjection) -> Tuple[bool, List[str]]:
        reasons = []
        if projection.game.sub_phase != Game.SubPhase.OTHER_BUSINESS:
            reasons.append(R.ONLY_OTHER_BUSINESS)
        if not disbanding_forces_proposal_available(projection):
            reasons.append(R.NO_RESERVE_FORCES_TO_DISBAND)
        return len(reasons) == 0, reasons

    @classmethod
    def get_options(cls, projection: GameStateProjection) -> dict:
        all_legions = sorted(
            [l for l in projection.legions if not l.destroyed],
            key=lambda l: l.number,
        )
        all_fleets = sorted(
            [f for f in projection.fleets if not f.destroyed],
            key=lambda f: f.number,
        )

        def ineligibility(f):
            reasons = []
            if f.campaign_id is not None:
                war_name = get_war_name_for_campaign(f.campaign_id, projection)
                reasons.append(R.deployed_to(war_name))
            if getattr(f, "recently_raised", False):
                reasons.append(R.RECENTLY_RAISED_THIS_TURN)
            return reasons

        return {
            "legion_ids": get_force_options_with_availability(all_legions, ineligibility),
            "fleet_ids": get_force_options_with_availability(all_fleets, ineligibility),
        }

    @classmethod
    def sanitize(cls, options: dict, parameters: dict) -> dict:
        sanitized = dict(parameters)
        valid_legion_ids = {o["id"] for o in options.get("legion_ids", []) if o.get("available", True)}
        valid_fleet_ids = {o["id"] for o in options.get("fleet_ids", []) if o.get("available", True)}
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
        valid_legion_ids = {o["id"] for o in options.get("legion_ids", []) if o.get("available", True)}
        valid_fleet_ids = {o["id"] for o in options.get("fleet_ids", []) if o.get("available", True)}

        legion_ids = parameters.get("legion_ids") or []
        fleet_ids = parameters.get("fleet_ids") or []

        if not legion_ids and not fleet_ids:
            errors.append(V.AT_LEAST_ONE_FORCE_REQUIRED)
            return errors

        for lid in legion_ids:
            if lid not in valid_legion_ids:
                errors.append(V.legion_not_available(lid, "disbanding"))
        for fid in fleet_ids:
            if fid not in valid_fleet_ids:
                errors.append(V.fleet_not_available(fid, "disbanding"))

        if not errors:
            from rorapp.models import Measure
            if projection.has_defeated_measure(
                Measure.Type.DISBAND_FORCES,
                {"legion_ids": legion_ids, "fleet_ids": fleet_ids},
            ):
                errors.append(V.PREVIOUSLY_REJECTED)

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

