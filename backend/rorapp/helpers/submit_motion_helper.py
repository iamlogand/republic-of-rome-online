from __future__ import annotations

from typing import List, Optional, Tuple, TYPE_CHECKING

from rorapp.classes.faction_status_item import FactionStatusItem
from rorapp.helpers.senate_proposal import log_proposal
from rorapp.measures.meta.registry import measure_registry
from rorapp.models import Faction, Game, Measure, Motion, Senator

if TYPE_CHECKING:
    from rorapp.game_state.game_state_live import GameStateLive
    from rorapp.game_state.game_state_snapshot import GameStateSnapshot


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

    # Generate descriptions and check defeated proposals
    descriptions: List[str] = []
    for measure in measures:
        measure_cls = measure_registry.get(measure.type)
        if not measure_cls:
            return False, f"Unknown measure type: {measure.type}"
        description = measure_cls.get_description(game_id, measure.parameters)
        if game.has_defeated_proposal(description):
            return False, "This proposal was previously rejected"
        descriptions.append(description)

    # Set current proposal
    game.current_proposal = "; ".join(descriptions)
    game.save()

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


def has_pm_submittable_motion(
    game_state: GameStateLive | GameStateSnapshot, faction_id: int
) -> bool:
    """Check whether the PM faction has a BUILDING motion ready to submit.

    Used by voting actions to determine availability when no current_proposal
    is set yet — the first voting action by the PM auto-submits the motion.
    """
    motion = Motion.objects.filter(
        game=game_state.game,
        status=Motion.Status.BUILDING,
        owner_id=faction_id,
        proposed_via_tribune=False,
    ).first()
    if not motion:
        return False
    measures = list(motion.measures.order_by("position"))
    return bool(measures) and not any(m.validation_errors for m in measures)


def auto_submit_pm_motion(game_id: int, faction_id: int) -> bool:
    """Submit the PM's BUILDING motion, returning True on success.

    Called at the start of a voting action's execute() when the motion hasn't
    been submitted yet.
    """
    faction = Faction.objects.get(game=game_id, id=faction_id)
    motion = Motion.objects.filter(
        game_id=game_id,
        status=Motion.Status.BUILDING,
        owner_id=faction_id,
        proposed_via_tribune=False,
    ).first()
    if not motion:
        return False
    success, _ = submit_motion_for_voting(game_id, motion, faction)
    return success
