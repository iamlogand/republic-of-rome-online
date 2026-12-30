from typing import Iterable, Optional

from django.db.models import QuerySet

from rorapp.models import EnemyLeader, War


def get_matching_wars(
    game_id: int,
    leader: EnemyLeader,
    statuses: Optional[Iterable[str]] = None,
) -> QuerySet[War]:
    """Return Wars associated with this Enemy Leader by series or individual War."""
    if leader.war_name:
        wars = War.objects.filter(game=game_id, name=leader.war_name)
    elif leader.series_name:
        wars = War.objects.filter(game=game_id, series_name=leader.series_name)
    else:
        wars = War.objects.none()

    if statuses is not None:
        wars = wars.filter(status__in=statuses)
    return wars.order_by("index")
