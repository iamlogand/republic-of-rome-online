from typing import List

from rorapp.game_state.game_state_projection import GameStateProjection
from rorapp.helpers.hot.force_strength import force_strength
from rorapp.models import War


def get_matching_enemy_leader_strength(
    projection: GameStateProjection, war: War
) -> int:
    """Sum strength of active enemy leaders associated with a war, using projection data."""
    total = 0
    for leader in projection.enemy_leaders:
        if leader.dead or not leader.active:
            continue
        if leader.war_name == war.name:
            total += leader.strength
        elif (
            leader.war_name is None
            and war.series_name
            and leader.series_name == war.series_name
        ):
            total += leader.strength
    return total


def requires_force_consent_projected(
    projection: GameStateProjection,
    war: War,
    land_force: int,
    naval_force: int,
    military: int,
) -> bool:
    """Check if a command requires consent because forces are below the enemy strength."""
    leader_strength = get_matching_enemy_leader_strength(projection, war)
    if war.naval_strength > 0:
        return force_strength(naval_force, military) < war.naval_strength + leader_strength
    return force_strength(land_force, military) < war.land_strength + leader_strength
