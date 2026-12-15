from typing import Dict, List

from rorapp.game_state.game_state_projection import GameStateProjection
from rorapp.game_state.game_state_snapshot import GameStateSnapshot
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

    available_types = _get_available_measure_types(projection)
    motion.available_measure_types = available_types
    motion.save(update_fields=["available_measure_types"])


def _get_available_measure_types(
    projection: GameStateProjection,
) -> Dict[str, dict]:
    """Check which measure types can still be added, with reasons for unavailability."""
    result = {}
    for measure_type, measure_cls in measure_registry.items():
        available, reasons = measure_cls.is_available(projection)
        result[measure_type] = {"available": available, "reasons": reasons}
    return result
