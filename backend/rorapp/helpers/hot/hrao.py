from typing import Optional, Tuple

from rorapp.helpers.hot.game_data import get_senator_codes
from rorapp.models import Senator


MAJOR_OFFICES = [
    Senator.Title.DICTATOR,
    Senator.Title.ROME_CONSUL,
    Senator.Title.FIELD_CONSUL,
    Senator.Title.CENSOR,
    Senator.Title.MASTER_OF_HORSE,
    Senator.Title.PROCONSUL,
]


def rank_key(senator: Senator) -> Tuple[int, int, int, int, str]:
    office_rank = len(MAJOR_OFFICES)
    for rank, office in enumerate(MAJOR_OFFICES):
        if senator.has_title(office):
            office_rank = rank
            break
    family_code, statesman_letter = get_senator_codes(senator.code)
    return (
        office_rank,
        -senator.influence,
        -senator.oratory,
        int(family_code),
        statesman_letter,
    )


def highest_ranking_senator(
    senators: list[Senator],
    exclude_stepped_down: bool = False,
) -> Optional[Senator]:
    candidates = [
        s
        for s in senators
        if not exclude_stepped_down
        or not s.has_status_item(Senator.StatusItem.STEPPED_DOWN)
    ]
    if not candidates:
        return None

    return sorted(candidates, key=rank_key)[0]
