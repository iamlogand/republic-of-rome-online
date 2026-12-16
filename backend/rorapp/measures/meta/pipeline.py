from typing import Dict, List, Optional

from rorapp.game_state.game_state_projection import GameStateProjection
from rorapp.game_state.game_state_snapshot import GameStateSnapshot
from rorapp.measures.meta.measure_base import GroupType
from rorapp.measures.meta.registry import measure_registry
from rorapp.models import Measure, Motion


def run_pipeline(motion: Motion) -> None:
    """Recompute parameter_options for each measure and available_measure_types
    for the motion. Sanitizes parameters and persists everything."""

    snapshot = GameStateSnapshot(motion.game_id)
    projection = GameStateProjection(snapshot)
    measures = list(motion.measures.order_by("position"))

    for measure in measures:
        measure_cls = measure_registry.get(measure.type)
        if not measure_cls:
            continue

        options = measure_cls.get_options(projection)
        sanitized = measure_cls.sanitize(options, measure.parameters)

        measure.parameter_options = options
        measure.parameters = sanitized

        errors = measure_cls.validate(projection, sanitized)
        measure.validation_errors = errors
        measure.save(
            update_fields=["parameter_options", "parameters", "validation_errors"]
        )

        if not errors:
            measure_cls.project(projection, sanitized)

    motion_group_type = _get_motion_group_type(measures)
    available_types = _get_available_measure_types(projection, motion_group_type)
    motion.available_measure_types = available_types
    motion.save(update_fields=["available_measure_types"])


def execute_motion(motion: Motion) -> None:
    """Execute all measures of a passed motion in order."""
    measures = list(motion.measures.order_by("position"))
    for measure in measures:
        measure_cls = measure_registry.get(measure.type)
        if not measure_cls:
            continue
        measure_cls.execute(motion.game_id, measure.parameters)


def _get_motion_group_type(measures: List[Measure]) -> Optional[GroupType]:
    """Derive the motion's effective group type from its existing measures."""
    if not measures:
        return None
    first_cls = measure_registry.get(measures[0].type)
    if not first_cls:
        return None
    return first_cls.group_type


def _get_available_measure_types(
    projection: GameStateProjection,
    motion_group_type: Optional[GroupType],
) -> Dict[str, dict]:
    """Check which measure types can still be added, with reasons for unavailability."""
    result = {}
    for measure_type, measure_cls in measure_registry.items():
        reasons: List[str] = []

        if motion_group_type is not None:
            if motion_group_type == GroupType.NONE:
                reasons.append("Motion already has a standalone measure")
            elif measure_cls.group_type != motion_group_type:
                reasons.append(
                    f"Incompatible with current motion type ({motion_group_type.value})"
                )

        if not reasons:
            available, game_reasons = measure_cls.is_available(projection)
            reasons.extend(game_reasons)

        result[measure_type] = {
            "available": len(reasons) == 0,
            "reasons": reasons,
        }
    return result
