from typing import Optional

from django.db import transaction

from rorapp.engine.measure_pipeline import run_measure_pipeline
from rorapp.engine.tick import tick
from rorapp.models import Faction, Game, Measure, Motion


def rebuild_motion_measures(
    game_id: int,
    motion_id: int,
    incoming_measures: list[dict],
    faction: Faction,
) -> Optional[Motion]:
    """Replace a BUILDING motion's measures with incoming data, run the
    measure pipeline, and restore consent state for unchanged measures.

    Returns the refreshed Motion on success, or None if the update is
    rejected (motion not found, wrong status/owner, pending consent).
    """

    valid_types = {choice[0] for choice in Measure.Type.choices}
    for entry in incoming_measures:
        if not isinstance(entry, dict) or entry.get("type") not in valid_types:
            return None

    with transaction.atomic():
        Game.objects.select_for_update().get(id=game_id)
        try:
            motion = Motion.objects.select_for_update().get(
                id=motion_id, game=game_id
            )
        except Motion.DoesNotExist:
            return None

        if motion.status != Motion.Status.BUILDING:
            return None
        if motion.owner_id != faction.id:
            return None

        previous = list(motion.measures.order_by("position"))
        if any(Measure.ConsentStatus.REQUESTED in m.consents.values() for m in previous):
            return None

        motion.measures.all().delete()
        for position, entry in enumerate(incoming_measures):
            Measure.objects.create(
                motion=motion,
                type=entry["type"],
                position=position,
                parameters=entry.get("parameters", {}),
            )

        run_measure_pipeline(motion, previous)

        tick(game_id)

    motion.refresh_from_db(fields=["available_measure_types"])
    return motion
