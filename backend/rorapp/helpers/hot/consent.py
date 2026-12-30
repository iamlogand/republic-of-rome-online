from __future__ import annotations

from typing import TYPE_CHECKING

from rorapp.game_state.game_state_projection import GameStateProjection
from rorapp.helpers.hot.active_motion import _get_measures, get_building_motion
from rorapp.measures.meta.registry import measure_registry
from rorapp.models import Measure, Motion, Senator

if TYPE_CHECKING:
    from rorapp.game_state.game_state_snapshot import GameStateSnapshot


def required_consents(
    projection: GameStateProjection, measure: Measure, owner_id: int
) -> tuple[int, ...]:
    """The builder implicitly consents on behalf of their own senators."""
    cls = measure_registry.get(measure.type)
    if not cls or measure.validation_errors:
        return ()
    ids = cls.get_consent_senator_ids(projection, measure.parameters)
    return tuple(
        sid for sid in ids
        if (senator := projection.get_senator(sid)) and senator.faction_id != owner_id
    )


def draft_requirements(snapshot: GameStateSnapshot) -> dict[int, tuple[int, ...]]:
    """Replay preceding measures once, in the same order as the draft pipeline."""
    requirements: dict[int, tuple[int, ...]] = {}
    for motion in snapshot.motions:
        if motion.status != Motion.Status.BUILDING:
            continue
        measures = _get_measures(motion)
        if not measures:
            continue
        projection = GameStateProjection(snapshot)
        for measure in measures:
            requirements[measure.id] = required_consents(projection, measure, motion.owner_id)
            cls = measure_registry.get(measure.type)
            if cls and not measure.validation_errors and measure is not measures[-1]:
                cls.project(projection, measure.parameters)
    return requirements


def pending_request(snapshot: GameStateSnapshot) -> tuple[Measure, Senator] | None:
    motion = get_building_motion(snapshot.motions)
    if motion:
        for measure in _get_measures(motion):
            for sid in snapshot.outstanding_consents(measure):
                if measure.is_consent_requested(sid):
                    senator = snapshot.get_senator(sid)
                    if senator:
                        return measure, senator
    return None


def requestable(snapshot: GameStateSnapshot, faction_id: int) -> dict[int, Measure]:
    """One request at a time. For repeated senators use the earliest measure."""
    motion = get_building_motion(snapshot.motions)
    if not motion or motion.owner_id != faction_id or pending_request(snapshot):
        return {}
    targets: dict[int, Measure] = {}
    for measure in _get_measures(motion):
        for sid in snapshot.outstanding_consents(measure):
            targets.setdefault(sid, measure)
    return targets
