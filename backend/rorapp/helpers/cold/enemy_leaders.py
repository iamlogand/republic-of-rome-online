from typing import Optional

from django.db.models import Q, QuerySet

from rorapp.models import EnemyLeader, War


def get_matching_enemy_leaders(
    game_id: int, war: War, active: Optional[bool] = None
) -> QuerySet[EnemyLeader]:
    """Return Enemy Leaders associated with this War by series or individual War."""
    association = Q(war_name=war.name)
    if war.series_name:
        association |= Q(war_name__isnull=True, series_name=war.series_name)

    leaders = EnemyLeader.objects.filter(game=game_id, dead=False).filter(association)
    if active is not None:
        leaders = leaders.filter(active=active)
    return leaders


