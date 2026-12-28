from typing import Any, Dict, Optional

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
    named_senator_ids: Optional[list[int]] = None,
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
    if named_senator_ids:
        for senator_id in named_senator_ids:
            motion.add_senator_role(senator_id, Motion.SenatorRole.NAMED_IN_PROPOSAL)
        motion.save(update_fields=["senator_roles"])
    if measure_type:
        params = parameters or {}
        Measure.objects.create(
            motion=motion,
            type=measure_type,
            parameters=params,
        )
    return motion


def complete_voting(game: Game) -> None:
    motion = Motion.objects.get(game=game, status=Motion.Status.VOTING)
    for faction in game.factions.all():
        motion.faction_abstain(faction.id, [])
    motion.save(update_fields=["faction_voting_states"])
