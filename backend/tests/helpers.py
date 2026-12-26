from typing import Any, Dict, Optional

from rorapp.measures.meta.registry import measure_registry
from rorapp.models import Faction, Game, Measure, Motion


def create_test_motion(
    game: Game,
    *,
    votes_yea: int = 0,
    votes_nay: int = 0,
    measure_type: Optional[str] = None,
    parameters: Optional[Dict[str, Any]] = None,
    status: str = Motion.Status.VOTING,
    senator_roles: Optional[Dict[str, list]] = None,
    owner: Optional[Faction] = None,
) -> Motion:
    """Create a Motion (and optionally a Measure) for test setup.

    vote_modifiers are used to set the desired vote counts:
    - votes_yea -> popular_appeal_yea
    - votes_nay -> accused_influence_nay
    """
    if owner is None:
        owner = Faction.objects.filter(game=game).first()
    assert owner is not None
    vote_modifiers = {}
    if votes_yea:
        vote_modifiers["popular_appeal_yea"] = votes_yea
    if votes_nay:
        vote_modifiers["accused_influence_nay"] = votes_nay
    motion = Motion.objects.create(
        game=game,
        status=status,
        turn=game.turn,
        owner=owner,
        vote_modifiers=vote_modifiers,
        senator_roles=senator_roles or {},
    )
    if measure_type:
        params = parameters or {}
        measure_cls = measure_registry.get(measure_type)
        canonical = params
        description = ""
        if measure_cls:
            if hasattr(measure_cls, "canonical_params"):
                canonical = measure_cls.canonical_params(params)
            try:
                description = measure_cls.get_description(game.id, params)
            except Exception:
                pass
        Measure.objects.create(
            motion=motion,
            type=measure_type,
            parameters=params,
            canonical_parameters=canonical,
            description=description,
        )
    return motion
