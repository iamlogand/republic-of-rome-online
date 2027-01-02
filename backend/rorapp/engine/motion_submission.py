import json
from collections import Counter
from typing import List, Tuple

from rorapp.classes.faction_status_item import FactionStatusItem
from rorapp.game_state.game_state_snapshot import GameStateSnapshot
from rorapp.helpers.cold.active_motion import get_current_description
from rorapp.helpers.hot.measure import canonical_parameters
from rorapp.measures.meta.registry import measure_registry
from rorapp.models import Faction, Game, Log, Measure, Motion, Senator

DEFEATED_STATUSES = [
    Motion.Status.REJECTED,
    Motion.Status.VETOED,
    Motion.Status.ACCUSED_FREED,
]


def _stable_json(params: dict) -> str:
    """Produce a deterministic JSON string for dict comparison."""
    return json.dumps(params, sort_keys=True)


def is_defeated_motion_duplicate(game: Game, measures: List[Measure]) -> bool:
    """Check if the exact same combination of measures was previously defeated.

    Used by submit_motion_for_voting to prevent re-submitting a rejected
    proposal.  Compares canonical parameters using dict equality.
    """
    current_sig = Counter(
        (m.type, _stable_json(canonical_parameters(m))) for m in measures
    )

    defeated_motions = Motion.objects.filter(
        game=game, turn=game.turn, status__in=DEFEATED_STATUSES
    ).prefetch_related("measures")
    for motion in defeated_motions:
        defeated_sig = Counter(
            (m.type, _stable_json(canonical_parameters(m)))
            for m in motion.measures.all()
        )
        if current_sig == defeated_sig:
            return True
    return False


def submit_motion_for_voting(
    game_id: int, motion: Motion, faction: Faction
) -> Tuple[bool, str]:
    """Transition a BUILDING motion to VOTING.

    Returns (success, error_message). On success error_message is empty.
    """

    if (
        motion.status != Motion.Status.BUILDING
        or motion.owner_id != faction.id
        or motion.game_id != game_id
    ):
        return False, "Only the owner can submit a building motion."

    snapshot = GameStateSnapshot(game_id)
    game = snapshot.game
    draft = next((m for m in snapshot.motions if m.id == motion.id), None)
    if not draft or draft.status != Motion.Status.BUILDING or draft.owner_id != faction.id:
        return False, "Only the owner can submit a building motion."
    measures = list(draft.measures.all())

    if not measures:
        return False, "Motion has no measures"

    if any(m.validation_errors for m in measures):
        return False, "Motion has invalid measures"

    if any(snapshot.outstanding_consents(m) for m in measures):
        return False, "Not all required consents have been granted"

    # Validate measure types and check if this exact motion was previously defeated
    for measure in measures:
        measure_cls = measure_registry.get(measure.type)
        if not measure_cls:
            return False, f"Unknown measure type: {measure.type}"

    if is_defeated_motion_duplicate(game, measures):
        return False, "This proposal was previously rejected"

    # Transition motion to voting
    motion.status = Motion.Status.VOTING
    motion.save(update_fields=["status"])

    # Mark named senators
    named_ids: set[int] = set()
    for measure in measures:
        measure_cls = measure_registry.get(measure.type)
        if measure_cls:
            named_ids.update(measure_cls.get_named_senator_ids(measure.parameters))
    for senator_id in named_ids:
        motion.add_senator_role(senator_id, Motion.SenatorRole.NAMED_IN_PROPOSAL)
    if named_ids:
        motion.save(update_fields=["senator_roles"])

    if motion.proposed_via_tribune:
        faction.add_status_item(FactionStatusItem.PROPOSED_VIA_TRIBUNE)
        faction.save(update_fields=["status_items"])
    _log_proposal(game_id, faction, game, motion.proposed_via_tribune)

    # Run measure-specific submission hooks (e.g. prosecution setup)
    for measure in measures:
        measure_cls = measure_registry.get(measure.type)
        if measure_cls:
            measure_cls.prepare_for_voting(game, motion, measure.parameters)

    return True, ""


def _log_proposal(
    game_id: int, faction: Faction, game: Game, is_tribune_proposal: bool
) -> None:
    description = get_current_description(game) or ""
    if is_tribune_proposal:
        Log.create_object(
            game_id,
            f"{faction.display_name} used their Tribune to propose the motion: {description}.",
        )
    else:
        presiding_magistrate = next(
            (
                s
                for s in faction.senators.all()
                if s.has_title(Senator.Title.PRESIDING_MAGISTRATE)
            ),
            None,
        )
        name = presiding_magistrate.display_name if presiding_magistrate else faction.display_name
        Log.create_object(
            game_id,
            f"{name} proposed the motion: {description}.",
        )
