from typing import List

from rorapp.helpers.hot.dictator_candidates import holds_disqualifying_office
from rorapp.models import Senator


def get_eligible_master_of_horse_candidates(
    senators, dictator_id: int
) -> List[Senator]:
    return [
        s
        for s in senators
        if s.alive
        and s.location == "Rome"
        and s.faction
        and not holds_disqualifying_office(s)
        and s.id != dictator_id
    ]
