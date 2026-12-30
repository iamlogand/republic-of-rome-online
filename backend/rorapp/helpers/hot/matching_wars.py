from typing import Iterable

from rorapp.models import War


def matching_war_multiplier(war: War, wars: Iterable[War]) -> int:
    """Strength multiplier once the war is fought, so it counts as active (1.07.332)."""
    if not war.series_name:
        return 1
    return 1 + sum(
        1
        for w in wars
        if w.id != war.id
        and w.series_name == war.series_name
        and w.status == War.Status.ACTIVE
    )
