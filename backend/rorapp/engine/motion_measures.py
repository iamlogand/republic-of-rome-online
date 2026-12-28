import json
from typing import Optional

from django.db import transaction

from rorapp.engine.measure_pipeline import run_measure_pipeline
from rorapp.engine.tick import tick
from rorapp.models import Faction, Measure, Motion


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

        # Reject updates while any measure has a pending consent request
        if motion.measures.filter(
            consent_requested=True, consent_granted=False
        ).exists():
            return None

        # Snapshot consent state from old measures keyed by (type, params_json)
        old_consent = {}
        for m in motion.measures.all():
            if m.consented_senator_ids or m.consent_granted:
                key = (m.type, json.dumps(m.parameters, sort_keys=True))
                old_consent[key] = {
                    "consented_senator_ids": list(m.consented_senator_ids),
                    "consent_granted": m.consent_granted,
                }

        motion.measures.all().delete()
        for position, entry in enumerate(incoming_measures):
            Measure.objects.create(
                motion=motion,
                type=entry["type"],
                position=position,
                parameters=entry.get("parameters", {}),
            )

        run_measure_pipeline(motion)

        # Restore consent state for unchanged measures
        if old_consent:
            for m in motion.measures.all():
                key = (m.type, json.dumps(m.parameters, sort_keys=True))
                if key in old_consent and m.consent_required:
                    saved = old_consent[key]
                    m.consented_senator_ids = saved["consented_senator_ids"]
                    m.consent_granted = saved["consent_granted"]
                    m.save(update_fields=["consented_senator_ids", "consent_granted"])

        tick(game_id)

    motion.refresh_from_db(fields=["available_measure_types"])
    return motion
