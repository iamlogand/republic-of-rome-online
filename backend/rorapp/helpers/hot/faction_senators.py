from typing import List

from rorapp.models.senator import Senator


def get_faction_senators(
    senators: List[Senator], faction_id: int, alive: bool = True
) -> List[Senator]:
    """Return senators belonging to the given faction.

    By default only alive senators are returned.  Pass ``alive=False``
    to include dead senators as well.
    """
    return [
        s
        for s in senators
        if s.faction
        and s.faction.id == faction_id
        and (not alive or s.alive)
    ]
