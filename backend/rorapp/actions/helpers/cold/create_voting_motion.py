from __future__ import annotations

from typing import List

from rorapp.models import Faction, Game, Measure, Motion, Senator


def create_voting_motion(
    game: Game,
    faction: Faction,
    measure_type: str,
    params: dict,
    description: str,
    named_senators: List[Senator] | None = None,
) -> Motion:
    """Create a Motion in VOTING status with a single Measure.

    If *named_senators* is provided, each senator is marked with
    NAMED_IN_PROPOSAL on both the motion and the senator model.
    """
    motion = Motion.objects.create(
        game=game,
        status=Motion.Status.VOTING,
        turn=game.turn,
        owner=faction,
        vote_modifiers={},
    )
    Measure.objects.create(
        motion=motion,
        type=measure_type,
        position=0,
        parameters=params,
        canonical_parameters=params,
        description=description,
    )
    if named_senators:
        for senator in named_senators:
            motion.add_senator_role(
                senator.id, Motion.SenatorRole.NAMED_IN_PROPOSAL
            )
            senator.add_status_item(Senator.StatusItem.NAMED_IN_PROPOSAL)
        motion.save(update_fields=["senator_roles"])
        Senator.objects.bulk_update(named_senators, ["status_items"])
    return motion
