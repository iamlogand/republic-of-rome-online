from typing import Iterable, List

from rorapp.models import Senator

SENATORS_REQUIRED_IN_ROME = 8


def unaligned_senators_in_rome(senators: Iterable[Senator]) -> List[Senator]:
    return [
        senator
        for senator in senators
        if senator.alive and not senator.faction_id and senator.location == "Rome"
    ]
