from typing import Dict, List, Optional

import rorapp.measures.meta.measure_available_reasons as R
from rorapp.game_state.game_state_projection import GameStateProjection
from rorapp.game_state.game_state_snapshot import GameStateSnapshot
from rorapp.game_state.persist_projection import persist_projection
from rorapp.measures.meta.base import GroupType
from rorapp.measures.meta.registry import measure_registry
from rorapp.models import Measure, Motion


def run_measure_pipeline(motion: Motion) -> None:
    """Recompute parameter_options for each measure and available_measure_types
    for the motion. Sanitizes parameters and persists everything."""

    snapshot = GameStateSnapshot(motion.game_id)
    projection = GameStateProjection(snapshot)
    measures = _enforce_group_compatibility(list(motion.measures.order_by("position")))

    # The builder implicitly consents on behalf of their own senators.
    owner_senator_ids = {
        s.id for s in projection.senators if s.faction_id == motion.owner_id
    }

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

        # Compute consent requirements
        if not errors:
            consent_ids = [
                sid for sid in measure_cls.get_consent_senator_ids(projection, sanitized)
                if sid not in owner_senator_ids
            ]
            pending_ids = [
                sid for sid in consent_ids
                if sid not in measure.consented_senator_ids
            ]
            measure.consent_required = len(pending_ids) > 0
            if pending_ids:
                measure.consent_senator_id = pending_ids[0]
            else:
                measure.consent_senator_id = None
            # If consent is no longer required, clear consent state
            if not consent_ids:
                measure.consent_required = False
                measure.consent_requested = False
                measure.consent_granted = False
                measure.consent_senator_id = None
                measure.consented_senator_ids = []
            # If all required senators have consented
            elif not pending_ids:
                measure.consent_granted = True
        else:
            measure.consent_required = False
            measure.consent_requested = False
            measure.consent_granted = False
            measure.consent_senator_id = None
            measure.consented_senator_ids = []

        measure.save(
            update_fields=[
                "parameter_options", "parameters", "validation_errors",
                "consent_required", "consent_requested", "consent_granted",
                "consent_senator_id", "consented_senator_ids",
            ]
        )

        if not errors:
            measure_cls.project(projection, sanitized)

    motion_group_type = _get_motion_group_type(measures)
    available_types = _get_available_measure_types(
        projection, motion_group_type, measures
    )
    motion.available_measure_types = available_types
    motion.save(update_fields=["available_measure_types"])


def execute_motion(motion: Motion) -> None:
    """Execute all measures of a passed motion in order.

    Validates each measure against current game state before executing.
    Raises RuntimeError if any measure is invalid — this guards against
    state drift between submission and execution (e.g. a senator dying).
    """
    measures = list(motion.measures.order_by("position"))

    snapshot = GameStateSnapshot(motion.game_id)
    projection = GameStateProjection(snapshot)
    # A passed motion must not block itself as a previously decided proposal.
    projection.motions = [m for m in projection.motions if m.id != motion.id]
    projection.executing_motion = motion

    for measure in measures:
        measure_cls = measure_registry.get(measure.type)
        if not measure_cls:
            raise RuntimeError(
                f"Unknown measure type '{measure.type}' in motion {motion.id}"
            )
        errors = measure_cls.validate(projection, measure.parameters)
        if errors:
            raise RuntimeError(
                f"Measure {measure.type} (position {measure.position}) in "
                f"motion {motion.id} failed validation at execution time: "
                f"{errors}"
            )
        measure_cls.project(projection, measure.parameters)
        measure.save(update_fields=["parameters"])

    persist_projection(projection)


def _enforce_group_compatibility(measures: List[Measure]) -> List[Measure]:
    """Remove measures that conflict with the last measure's group type.

    The last measure always wins: if it is standalone (NONE) only it survives;
    if it belongs to a named group, all measures sharing that group survive and
    the rest are deleted.
    """
    if not measures:
        return measures

    last_cls = measure_registry.get(measures[-1].type)
    if not last_cls:
        return measures

    last_group = last_cls.GROUP_TYPE

    to_keep: List[Measure] = []
    to_delete: List[Measure] = []

    for measure in measures:
        measure_cls = measure_registry.get(measure.type)
        if not measure_cls:
            to_delete.append(measure)
            continue

        if last_group == GroupType.NONE:
            # Standalone: only keep the last measure
            if measure is measures[-1]:
                to_keep.append(measure)
            else:
                to_delete.append(measure)
        else:
            # Named group: keep measures with the same group
            if measure_cls.GROUP_TYPE == last_group:
                to_keep.append(measure)
            else:
                to_delete.append(measure)

    if not to_delete:
        return measures

    for measure in to_delete:
        measure.delete()

    for i, measure in enumerate(to_keep):
        if measure.position != i:
            measure.position = i
            measure.save(update_fields=["position"])

    return to_keep


def _get_motion_group_type(measures: List[Measure]) -> Optional[GroupType]:
    """Derive the motion's effective group type from its existing measures."""
    if not measures:
        return None
    first_cls = measure_registry.get(measures[0].type)
    if not first_cls:
        return None
    return first_cls.GROUP_TYPE


def _get_available_measure_types(
    projection: GameStateProjection,
    motion_group_type: Optional[GroupType],
    measures: List[Measure],
) -> Dict[str, dict]:
    """Check which measure types can still be added, with reasons for unavailability."""
    existing_types = {m.type for m in measures}
    result = {}
    for measure_type, measure_cls in measure_registry.items():
        reasons: List[str] = []

        if motion_group_type is not None:
            if motion_group_type == GroupType.NONE:
                reasons.append(R.STANDALONE_MEASURE_EXISTS)
            elif measure_cls.GROUP_TYPE != motion_group_type:
                reasons.append(R.incompatible_motion_type(motion_group_type.value))

        if (
            not reasons
            and not measure_cls.ALLOW_MULTIPLE
            and measure_type in existing_types
        ):
            reasons.append(R.ALREADY_IN_MOTION)

        if not reasons:
            available, game_reasons = measure_cls.is_available(projection)
            reasons.extend(game_reasons)

        result[measure_type] = {
            "available": len(reasons) == 0,
            "reasons": reasons,
        }
    return result
