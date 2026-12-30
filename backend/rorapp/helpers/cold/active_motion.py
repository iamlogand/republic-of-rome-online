from typing import List, Optional, Tuple

from django.db.models import QuerySet

from rorapp.helpers.hot.measure import measure_description
from rorapp.models import Fleet, Legion, Measure, Motion
from rorapp.models.game import Game


def clear_building_motions(motions: QuerySet[Motion]) -> None:
    """Keep only drafts with measures in motion history."""
    drafts = motions.filter(status=Motion.Status.BUILDING)
    drafts.filter(measures__isnull=True).delete()
    drafts.update(status=Motion.Status.INVALIDATED)


def clear_unsubmitted_motions(game: Game) -> None:
    motions = Motion.objects.filter(game=game, turn=game.turn)
    motions.filter(status=Motion.Status.PENDING).delete()
    clear_building_motions(motions)


def get_voting_motion(game: Game) -> Optional[Motion]:
    return Motion.objects.filter(game=game, status=Motion.Status.VOTING).first()


def get_suspended_motion(game: Game) -> Optional[Motion]:
    return Motion.objects.filter(game=game, status=Motion.Status.SUSPENDED).first()


def has_active_proposal(game: Game) -> bool:
    return Motion.objects.filter(game=game, status=Motion.Status.VOTING).exists()


def auto_submit_building_motion(
    game_id: int, faction_id: int, proposed_via_tribune: bool
) -> Tuple[bool, str]:
    """Submit the faction's BUILDING motion for voting if no proposal is active.

    Returns (success, error_message). If a proposal is already active,
    returns (True, "") since no submission is needed.
    """
    from rorapp.engine import submit_motion_for_voting
    from rorapp.models import Faction

    game = Game.objects.get(id=game_id)
    if has_active_proposal(game):
        return True, ""

    motion = Motion.objects.filter(
        game=game,
        status=Motion.Status.BUILDING,
        owner_id=faction_id,
        proposed_via_tribune=proposed_via_tribune,
    ).first()
    if not motion:
        return False, "No proposal on the floor"

    faction = Faction.objects.get(game=game_id, id=faction_id)
    return submit_motion_for_voting(game_id, motion, faction)


def get_current_description(game: Game) -> Optional[str]:
    motion = get_voting_motion(game)
    if not motion:
        return None
    return compute_motion_description(motion)


def compute_motion_description(motion: Motion) -> str:
    measures = list(motion.measures.order_by("position"))
    descriptions = [measure_description(m, motion.game_id) for m in measures]
    return "; ".join(d for d in descriptions if d)


DEFEATED_STATUSES = [
    Motion.Status.REJECTED,
    Motion.Status.VETOED,
    Motion.Status.ACCUSED_FREED,
]


def get_defeated_measures(game: Game) -> List[Measure]:
    """Return all Measure objects from defeated motions in the current turn."""
    return list(
        Measure.objects.filter(
            motion__game=game,
            motion__turn=game.turn,
            motion__status__in=DEFEATED_STATUSES,
        )
    )


def has_unavailable_proposal(
    game: Game, measure_type: str, params_match: Optional[dict] = None
) -> bool:
    """Check if a motion with the given measure type and matching parameters
    has already been passed, vetoed, or invalidated this turn.

    Note: this checks a different status set from get_defeated_measures().
    get_defeated_measures() includes ACCUSED_FREED (prosecution acquittals
    block re-proposal of the same senator pairing) but excludes PASSED and
    INVALIDATED. This function includes PASSED and INVALIDATED (the same
    concession/land bill shouldn't be proposed twice) but excludes
    ACCUSED_FREED (an acquittal doesn't block unrelated proposals like
    concession awards).
    """
    unavailable_statuses = [
        Motion.Status.PASSED,
        Motion.Status.REJECTED,
        Motion.Status.VETOED,
        Motion.Status.INVALIDATED,
    ]
    motions = Motion.objects.filter(
        game=game, turn=game.turn, status__in=unavailable_statuses
    ).prefetch_related("measures")
    for motion in motions:
        for measure in motion.measures.all():
            if measure.type != measure_type:
                continue
            if params_match is None:
                return True
            if all(measure.parameters.get(k) == v for k, v in params_match.items()):
                return True
    return False


def get_disbanded_numbers(game: Game) -> Tuple[List[int], List[int]]:
    """Return (legion_numbers, fleet_numbers) disbanded this turn.

    Only relevant during the senate phase (1.09.63); after the senate
    adjourns the numbers are released for reuse.
    """
    if game.phase != Game.Phase.SENATE:
        return [], []
    motions = Motion.objects.filter(
        game=game, turn=game.turn, status=Motion.Status.PASSED
    ).prefetch_related("measures")
    legion_ids: List[int] = []
    fleet_ids: List[int] = []
    for motion in motions:
        for measure in motion.measures.all():
            if measure.type in (
                Measure.Type.DISBAND_FORCES,
                Measure.Type.REJECT_RHODIAN_ALLIANCE,
            ):
                legion_ids.extend(measure.parameters.get("legion_ids") or [])
                fleet_ids.extend(measure.parameters.get("fleet_ids") or [])
    legion_numbers = sorted(
        Legion.objects.filter(id__in=legion_ids).values_list("number", flat=True)
    )
    fleet_numbers = sorted(
        Fleet.objects.filter(id__in=fleet_ids).values_list("number", flat=True)
    )
    return legion_numbers, fleet_numbers


def is_consul_for_life_proposed(game: Game) -> bool:
    return Measure.objects.filter(
        motion__game=game,
        motion__turn=game.turn,
        type=Measure.Type.NOMINATE_CONSUL_FOR_LIFE,
    ).exists()
