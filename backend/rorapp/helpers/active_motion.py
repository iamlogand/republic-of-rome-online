from typing import List, Optional, Tuple

from rorapp.models import Measure, Motion
from rorapp.models.game import Game


def get_voting_motion(game: Game) -> Optional[Motion]:
    return Motion.objects.filter(game=game, status=Motion.Status.VOTING).first()


def get_suspended_motion(game: Game) -> Optional[Motion]:
    return Motion.objects.filter(game=game, status=Motion.Status.SUSPENDED).first()


def has_active_proposal(game: Game) -> bool:
    return Motion.objects.filter(game=game, status=Motion.Status.VOTING).exists()


def get_current_description(game: Game) -> Optional[str]:
    motion = get_voting_motion(game)
    if not motion:
        return None
    return compute_motion_description(motion)


def compute_motion_description(motion: Motion) -> str:
    from rorapp.measures.meta.registry import measure_registry

    measures = list(motion.measures.order_by("position"))
    descriptions = []
    for measure in measures:
        measure_cls = measure_registry.get(measure.type)
        if measure_cls:
            desc = measure_cls.get_description(motion.game_id, measure.parameters)
            if desc:
                descriptions.append(desc)
    return "; ".join(descriptions)


def get_defeated_proposals(game: Game) -> List[str]:
    defeated_statuses = [
        Motion.Status.REJECTED,
        Motion.Status.VETOED,
        Motion.Status.ACCUSED_FREED,
    ]
    motions = Motion.objects.filter(
        game=game, turn=game.turn, status__in=defeated_statuses
    ).prefetch_related("measures")
    descriptions = []
    for motion in motions:
        desc = compute_motion_description(motion)
        if desc:
            descriptions.append(desc)
    return descriptions


def has_defeated_proposal(game: Game, description: str) -> bool:
    return description in get_defeated_proposals(game)


def has_unavailable_proposal(
    game: Game, measure_type: str, params_match: Optional[dict] = None
) -> bool:
    """Check if a motion with the given measure type and matching parameters
    has already been passed, vetoed, or invalidated this turn."""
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
            if all(
                measure.parameters.get(k) == v for k, v in params_match.items()
            ):
                return True
    return False


def get_disbanded_numbers(game: Game) -> Tuple[List[int], List[int]]:
    """Return (legion_numbers, fleet_numbers) disbanded this turn."""
    motions = Motion.objects.filter(
        game=game, turn=game.turn, status=Motion.Status.PASSED
    ).prefetch_related("measures")
    legion_numbers: List[int] = []
    fleet_numbers: List[int] = []
    for motion in motions:
        for measure in motion.measures.all():
            if measure.type in (
                Measure.Type.DISBAND_FORCES,
                Measure.Type.REJECT_RHODIAN_ALLIANCE,
            ):
                legion_numbers.extend(
                    measure.parameters.get("disbanded_legion_numbers", [])
                )
                fleet_numbers.extend(
                    measure.parameters.get("disbanded_fleet_numbers", [])
                )
    return legion_numbers, fleet_numbers


def is_consul_for_life_proposed(game: Game) -> bool:
    return Measure.objects.filter(
        motion__game=game,
        motion__turn=game.turn,
        type=Measure.Type.NOMINATE_CONSUL_FOR_LIFE,
    ).exists()
