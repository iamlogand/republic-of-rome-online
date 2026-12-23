from typing import Dict, FrozenSet, List, Optional, Tuple

from rorapp.game_state.game_state_projection import GameStateProjection
from rorapp.game_state.game_state_snapshot import GameStateSnapshot
from rorapp.game_state.persist_projection import persist_projection
from rorapp.helpers.active_motion import _freeze_params, get_defeated_proposals
from rorapp.helpers.senate_proposal import log_proposal
from rorapp.measures.meta.base import GroupType
import rorapp.measures.meta.measure_available_reasons as R
from rorapp.measures.meta.registry import measure_registry
from rorapp.models import Faction, Game, Measure, Motion, Senator


def run_pipeline(motion: Motion) -> None:
    """Recompute parameter_options for each measure and available_measure_types
    for the motion. Sanitizes parameters and persists everything."""

    snapshot = GameStateSnapshot(motion.game_id)
    projection = GameStateProjection(snapshot)
    measures = _enforce_group_compatibility(
        list(motion.measures.order_by("position"))
    )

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
    available_types = _get_available_measure_types(projection, motion_group_type, measures)
    motion.available_measure_types = available_types
    motion.save(update_fields=["available_measure_types"])


def execute_motion(motion: Motion) -> None:
    """Execute all measures of a passed motion in order."""
    measures = list(motion.measures.order_by("position"))
    for measure in measures:
        measure_cls = measure_registry.get(measure.type)
        if not measure_cls:
            continue

        snapshot = GameStateSnapshot(motion.game_id)
        projection = GameStateProjection(snapshot)
        measure_cls.project(projection, measure.parameters)
        measure.save(update_fields=["parameters"])
        persist_projection(projection)


def submit_motion_for_voting(
    game_id: int, motion: Motion, faction: Faction
) -> Tuple[bool, str]:
    """Transition a BUILDING motion to VOTING.

    Returns (success, error_message). On success error_message is empty.
    """

    game = Game.objects.get(id=game_id)
    measures = list(motion.measures.order_by("position"))

    if not measures:
        return False, "Motion has no measures"

    if any(m.validation_errors for m in measures):
        return False, "Motion has invalid measures"

    # Validate measure types and check if this exact motion was previously defeated
    for measure in measures:
        measure_cls = measure_registry.get(measure.type)
        if not measure_cls:
            return False, f"Unknown measure type: {measure.type}"

    current_key = frozenset(
        _canonical_measure_key(m.type, m.parameters) for m in measures
    )
    if current_key in get_defeated_proposals(game):
        return False, "This proposal was previously rejected"

    # Populate description and canonical_parameters on each measure
    for measure in measures:
        measure_cls = measure_registry.get(measure.type)
        if measure_cls:
            try:
                measure.description = measure_cls.get_description(
                    game_id, measure.parameters
                )
            except Exception:
                measure.description = ""
            if hasattr(measure_cls, "canonical_params"):
                measure.canonical_parameters = measure_cls.canonical_params(
                    measure.parameters
                )
            else:
                measure.canonical_parameters = measure.parameters
    Measure.objects.bulk_update(
        measures, ["description", "canonical_parameters"]
    )

    # Transition motion to voting
    motion.status = Motion.Status.VOTING
    motion.save(update_fields=["status"])

    # Mark named senators
    senators = list(Senator.objects.filter(game=game, alive=True))
    named_ids: set[int] = set()
    for measure in measures:
        measure_cls = measure_registry.get(measure.type)
        if measure_cls:
            named_ids.update(measure_cls.get_named_senator_ids(measure.parameters))
    for senator in senators:
        if senator.id in named_ids:
            senator.add_status_item(Senator.StatusItem.NAMED_IN_PROPOSAL)
    Senator.objects.bulk_update(
        [s for s in senators if s.id in named_ids], ["status_items"]
    )

    # Log the proposal
    log_proposal(game_id, faction, game)

    # Run measure-specific submission hooks (e.g. prosecution setup)
    for measure in measures:
        measure_cls = measure_registry.get(measure.type)
        if measure_cls:
            measure_cls.prepare_for_voting(game, motion, measure.parameters)

    return True, ""


def _canonical_measure_key(
    measure_type: str, params: dict
) -> Tuple[str, tuple]:
    """Build a hashable key for a (type, params) pair, applying canonical_params
    if the measure class defines it."""
    measure_cls = measure_registry.get(measure_type)
    if measure_cls and hasattr(measure_cls, "canonical_params"):
        params = measure_cls.canonical_params(params)
    return (measure_type, _freeze_params(params))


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
                reasons.append(
                    R.incompatible_motion_type(motion_group_type.value)
                )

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
