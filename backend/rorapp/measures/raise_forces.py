from typing import List, Tuple

from rorapp.classes.concession import Concession
from rorapp.classes.game_effect_item import GameEffect
from rorapp.game_state.game_state_projection import GameStateProjection
from rorapp.helpers.proposal_available import raising_forces_proposal_available
from rorapp.helpers.text import format_list, pluralize
from rorapp.helpers.unit_lists import unit_list_to_string
from rorapp.measures.meta.measure_base import GroupType, MeasureBase, ParameterSchema
from rorapp.models import Fleet, Game, Legion, Senator


class RaiseForcesMeasure(MeasureBase):
    group_type = GroupType.RECRUITMENT

    class parameter_schema(ParameterSchema):
        legion_count: int | None = None
        fleet_count: int | None = None

    @classmethod
    def _get_recruitment_context(cls, projection: GameStateProjection) -> dict:
        game = projection.game
        manpower_shortage_count = game.count_effect(GameEffect.MANPOWER_SHORTAGE)
        cost_per_unit = 10 * (manpower_shortage_count + 1)
        max_new_legions = 25 - len(projection.legions) - len(projection.disbanded_legion_numbers)
        max_new_fleets = 25 - len(projection.fleets) - len(projection.disbanded_fleet_numbers)
        max_recruitment = game.state_treasury // cost_per_unit if cost_per_unit > 0 else 0
        return {
            "cost_per_unit": cost_per_unit,
            "max_new_legions": max(0, max_new_legions),
            "max_new_fleets": max(0, max_new_fleets),
            "max_recruitment": max_recruitment,
        }

    @classmethod
    def is_available(cls, projection: GameStateProjection) -> Tuple[bool, List[str]]:
        reasons = []
        if projection.game.sub_phase != Game.SubPhase.OTHER_BUSINESS:
            reasons.append("Only available during other business")
        if projection.game.has_effect(GameEffect.NO_RECRUITMENT):
            reasons.append("Recruitment is not allowed")
        if not raising_forces_proposal_available(projection):
            reasons.append("No forces available to raise or insufficient treasury")
        return len(reasons) == 0, reasons

    @classmethod
    def get_options(cls, projection: GameStateProjection) -> dict:
        ctx = cls._get_recruitment_context(projection)
        return {
            "legion_count": {
                "min": 0,
                "max": min(ctx["max_new_legions"], ctx["max_recruitment"]),
            },
            "fleet_count": {
                "min": 0,
                "max": min(ctx["max_new_fleets"], ctx["max_recruitment"]),
            },
            "cost_per_unit": ctx["cost_per_unit"],
            "max_recruitment": ctx["max_recruitment"],
        }

    @classmethod
    def sanitize(cls, options: dict, parameters: dict) -> dict:
        sanitized = dict(parameters)
        legion_max = options.get("legion_count", {}).get("max", 0)
        fleet_max = options.get("fleet_count", {}).get("max", 0)

        legion_count = sanitized.get("legion_count")
        if legion_count is not None and (legion_count < 0 or legion_count > legion_max):
            sanitized["legion_count"] = None

        fleet_count = sanitized.get("fleet_count")
        if fleet_count is not None and (fleet_count < 0 or fleet_count > fleet_max):
            sanitized["fleet_count"] = None

        return sanitized

    @classmethod
    def validate(cls, projection: GameStateProjection, parameters: dict) -> List[str]:
        errors = []
        ctx = cls._get_recruitment_context(projection)

        legion_count = parameters.get("legion_count") or 0
        fleet_count = parameters.get("fleet_count") or 0

        if legion_count + fleet_count == 0:
            errors.append("At least one legion or fleet must be raised")
            return errors

        if legion_count < 0:
            errors.append("Legion count cannot be negative")
        if fleet_count < 0:
            errors.append("Fleet count cannot be negative")
        if legion_count > ctx["max_new_legions"]:
            errors.append("Not enough legion numbers available")
        if fleet_count > ctx["max_new_fleets"]:
            errors.append("Not enough fleet numbers available")

        total_cost = (legion_count + fleet_count) * ctx["cost_per_unit"]
        if total_cost > projection.game.state_treasury:
            errors.append("The State cannot afford to recruit this many forces")

        if not errors:
            from rorapp.models import Measure
            if projection.has_defeated_proposal(
                Measure.Type.RAISE_FORCES,
                {"legion_count": legion_count, "fleet_count": fleet_count},
            ):
                errors.append("This proposal was previously rejected")

        return errors

    @classmethod
    def _build_description(cls, legion_count: int, fleet_count: int) -> str:
        parts = []
        if legion_count > 0:
            parts.append(pluralize(legion_count, "legion"))
        if fleet_count > 0:
            parts.append(pluralize(fleet_count, "fleet"))
        return f"Raise {' and '.join(parts)}"

    @classmethod
    def get_description(cls, game_id: int, parameters: dict) -> str:
        legion_count = parameters.get("legion_count") or 0
        fleet_count = parameters.get("fleet_count") or 0
        return cls._build_description(legion_count, fleet_count)

    @classmethod
    def get_named_senator_ids(cls, parameters: dict) -> List[int]:
        return []

    @classmethod
    def project(cls, projection: GameStateProjection, parameters: dict) -> None:
        legion_count = parameters.get("legion_count") or 0
        fleet_count = parameters.get("fleet_count") or 0

        if legion_count + fleet_count == 0:
            return

        manpower_shortage_count = projection.game.count_effect(GameEffect.MANPOWER_SHORTAGE)
        cost_per_unit = 10 * (manpower_shortage_count + 1)
        total_cost = (legion_count + fleet_count) * cost_per_unit
        projection.game.state_treasury -= total_cost

        # Determine unavailable numbers
        unavailable_legion_nums = set(
            l.number for l in projection.legions
        ) | set(projection.disbanded_legion_numbers)
        unavailable_fleet_nums = set(
            f.number for f in projection.fleets
        ) | set(projection.disbanded_fleet_numbers)

        new_legions: list[Legion] = []
        new_fleets: list[Fleet] = []

        for num in range(1, 26):
            if legion_count > 0 and num not in unavailable_legion_nums:
                legion = Legion(
                    id=projection.next_id(),
                    game_id=projection.game.id,
                    number=num,
                    recently_raised=True,
                )
                new_legions.append(legion)
                projection.legions.append(legion)
                legion_count -= 1
            if fleet_count > 0 and num not in unavailable_fleet_nums:
                fleet = Fleet(
                    id=projection.next_id(),
                    game_id=projection.game.id,
                    number=num,
                    recently_raised=True,
                )
                new_fleets.append(fleet)
                projection.fleets.append(fleet)
                fleet_count -= 1

        units_text = unit_list_to_string(list(new_legions), list(new_fleets))
        projection.log_messages.append(
            f"The State spent {total_cost}T to raise {units_text}."
        )

        # Handle concession earnings
        armaments_senator = None
        ship_building_senator = None
        for senator in projection.senators:
            if senator.captive:
                continue
            if new_legions and senator.has_concession(Concession.ARMAMENTS):
                armaments_senator = senator
            if new_fleets and senator.has_concession(Concession.SHIP_BUILDING):
                ship_building_senator = senator

        if armaments_senator or ship_building_senator:
            armaments_amount = ship_building_amount = 0
            if armaments_senator:
                armaments_amount = len(new_legions) * 2
                armaments_senator.talents += armaments_amount
                armaments_senator.add_corrupt_concession(Concession.ARMAMENTS)
            if ship_building_senator:
                # If same senator holds both, use the same object
                if armaments_senator and armaments_senator.id == ship_building_senator.id:
                    ship_building_senator = armaments_senator
                ship_building_amount = len(new_fleets) * 3
                ship_building_senator.talents += ship_building_amount
                ship_building_senator.add_corrupt_concession(Concession.SHIP_BUILDING)

            messages = []
            if (
                armaments_senator
                and ship_building_senator
                and armaments_senator.id == ship_building_senator.id
            ):
                messages.append(
                    f"{armaments_senator.display_name} earned "
                    f"{armaments_amount + ship_building_amount}T from the "
                    f"{Concession.ARMAMENTS.value} and {Concession.SHIP_BUILDING.value} concessions"
                )
            else:
                if armaments_senator:
                    messages.append(
                        f"{armaments_senator.display_name} earned "
                        f"{armaments_amount}T from the {Concession.ARMAMENTS.value} concession"
                    )
                if ship_building_senator:
                    messages.append(
                        f"{ship_building_senator.display_name} earned "
                        f"{ship_building_amount}T from the {Concession.SHIP_BUILDING.value} concession"
                    )

            projection.log_messages.append(format_list(messages) + ".")
