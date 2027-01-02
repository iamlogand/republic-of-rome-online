from typing import Optional, Tuple

from rorapp.helpers.hot.game_data import get_senator_codes
from rorapp.helpers.hot.senator_properties import get_display_name_with_faction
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


def assign_hrao_titles(
    senators: list[Senator],
    *,
    recalculate_hrao: bool = True,
    transfer_presiding_magistrate: bool = False,
) -> str | None:
    """Update titles in memory and return one announcement for the titles gained."""
    hrao = Senator.Title.HRAO
    pm = Senator.Title.PRESIDING_MAGISTRATE
    if recalculate_hrao:
        selected = highest_ranking_senator(
            [s for s in senators if s.alive and s.faction_id and s.location == "Rome"]
        )
    else:
        selected = next((s for s in senators if s.alive and s.has_title(hrao)), None)
    if selected is None:
        return None

    gained_hrao = not selected.has_title(hrao)
    gained_pm = transfer_presiding_magistrate and not selected.has_title(pm)
    for senator in senators:
        if senator is selected:
            continue
        if recalculate_hrao:
            senator.remove_title(hrao)
        if transfer_presiding_magistrate:
            senator.remove_title(pm)

    if gained_hrao:
        selected.add_title(hrao)
    if gained_pm:
        selected.add_title(pm)

    if gained_hrao:
        office = "HRAO and Presiding Magistrate" if gained_pm else "HRAO"
        return f"{get_display_name_with_faction(selected)} became {office}."
    if gained_pm:
        return f"{selected.display_name} became the new Presiding Magistrate."
    return None
