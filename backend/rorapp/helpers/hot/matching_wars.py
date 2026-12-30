from typing import Iterable, List

from rorapp.models import Campaign, War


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


def earlier_wars_without_commander(
    war: War, wars: Iterable[War], campaigns: Iterable[Campaign]
) -> List[War]:
    """Earlier active matching wars that Rome is not prosecuting (1.07.332)."""
    if not war.series_name:
        return []
    commanded_war_ids = {c.war_id for c in campaigns if c.commander_id is not None}
    return [
        w
        for w in sorted(wars, key=lambda w: w.index)
        if w.series_name == war.series_name
        and w.status == War.Status.ACTIVE
        and w.index < war.index
        and w.id not in commanded_war_ids
    ]
