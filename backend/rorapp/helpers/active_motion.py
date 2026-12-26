from __future__ import annotations

from typing import Any, FrozenSet, List, Optional, Tuple, TYPE_CHECKING

from rorapp.models import Fleet, Legion, Measure, Motion
from rorapp.models.game import Game

if TYPE_CHECKING:
    from rorapp.game_state.game_state_live import GameStateLive
    from rorapp.game_state.game_state_snapshot import GameStateSnapshot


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
    measures = list(motion.measures.order_by("position"))
    return "; ".join(m.description for m in measures if m.description)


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


def _freeze_value(v: Any) -> Any:
    """Return a canonical, hashable form of a value.

    Lists are sorted (for order-independent comparison) and dicts are
    converted to sorted tuples of (key, value) pairs.
    """
    if isinstance(v, list):
        frozen = tuple(_freeze_value(x) for x in v)
        try:
            return tuple(sorted(frozen))
        except TypeError:
            # Items not directly comparable (e.g. mixed types); preserve order
            return frozen
    if isinstance(v, dict):
        return tuple(sorted((k, _freeze_value(val)) for k, val in v.items()))
    return v


def freeze_params(params: dict) -> Tuple:
    return tuple(sorted((k, _freeze_value(v)) for k, v in params.items()))


def _measure_key(measure_type: str, params: dict) -> Tuple:
    """Return a hashable key for a (measure_type, params) pair.

    The caller is responsible for providing canonical parameters.
    """
    return (measure_type, freeze_params(params))


def _motion_key(motion: Motion) -> FrozenSet:
    """Return a canonical, order-independent key for a motion's measures.

    Reads canonical_parameters from each stored measure.
    """
    return frozenset(
        _measure_key(m.type, m.canonical_parameters)
        for m in motion.measures.all()
    )


def get_defeated_proposals(game: Game) -> List[FrozenSet]:
    """Return canonical keys for all defeated motions in the current turn.

    Each element is a frozenset of (_measure_key) tuples, one per measure in
    the motion, so comparison is order-independent for multi-measure motions.
    """
    defeated_statuses = [
        Motion.Status.REJECTED,
        Motion.Status.VETOED,
        Motion.Status.ACCUSED_FREED,
    ]
    motions = Motion.objects.filter(
        game=game, turn=game.turn, status__in=defeated_statuses
    ).prefetch_related("measures")
    return [key for motion in motions if (key := _motion_key(motion))]


def has_single_measure_proposal(
    defeated_proposals: List[FrozenSet], measure_type: str, params: dict
) -> bool:
    """Check if a single-measure proposal matching these params was defeated.

    The caller must provide canonical parameters.
    """
    key = frozenset({_measure_key(measure_type, params)})
    return key in defeated_proposals


def has_defeated_proposal(game: Game, measure_type: str, params: dict) -> bool:
    """Check if a single-measure proposal was defeated this turn.

    The caller must provide canonical parameters.
    """
    return has_single_measure_proposal(
        get_defeated_proposals(game), measure_type, params
    )


def has_unavailable_proposal(
    game: Game, measure_type: str, params_match: Optional[dict] = None
) -> bool:
    """Check if a motion with the given measure type and matching parameters
    has already been passed, vetoed, or invalidated this turn.

    Note: this checks a different status set from get_defeated_proposals().
    get_defeated_proposals() includes ACCUSED_FREED (prosecution acquittals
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
