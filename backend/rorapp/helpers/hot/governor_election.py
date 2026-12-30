from typing import List, Sequence

from rorapp.helpers.hot.active_motion import senator_is_named_in_active_motion
from rorapp.helpers.hot.hrao import MAJOR_OFFICES
from rorapp.models import Measure, Motion, Province, Senator

PROPOSAL_PREFIX = "Elect governor of "


def format_governor_proposal(province: Province, senator: Senator) -> str:
    return f"{PROPOSAL_PREFIX}{province.name}: {senator.display_name}"


def is_defeated_governor_pairing(
    province_id: int, senator_id: int, defeated_measures
) -> bool:
    """Check if a governor proposal for this province/senator was defeated."""
    return any(
        m.type == Measure.Type.ELECT_GOVERNOR
        and m.parameters.get("province") == province_id
        and m.parameters.get("senator") == senator_id
        for m in defeated_measures
    )


def holds_major_office(senator: Senator) -> bool:
    return any(senator.has_title(title) for title in MAJOR_OFFICES)


def governor_candidates(
    senators: Sequence[Senator], motions: List[Motion]
) -> List[Senator]:
    # The Senate fills a governorship from its membership in Rome, and the holder
    # of a Major Office may not be proposed as a Governor (1.09.5)
    return sorted(
        [
            senator
            for senator in senators
            if senator.alive
            and senator.location == "Rome"
            and not holds_major_office(senator)
            and not senator_is_named_in_active_motion(motions, senator.id)
        ],
        key=lambda senator: senator.family_name,
    )


def vacant_provinces(provinces: Sequence[Province]) -> List[Province]:
    return sorted(
        [province for province in provinces if province.governor_id is None],
        key=lambda province: province.name,
    )


def remaining_candidates(
    province: Province,
    candidates: Sequence[Senator],
    defeated_measures,
) -> List[Senator]:
    return [
        senator
        for senator in candidates
        if not is_defeated_governor_pairing(province.id, senator.id, defeated_measures)
    ]


def recallable_provinces(provinces: Sequence[Province]) -> List[Province]:
    # A governor may not be recalled on the turn he was elected (1.09.52)
    return sorted(
        [
            province
            for province in provinces
            if province.governor
            and not province.governor.rebel
            and not province.recently_elected
        ],
        key=lambda province: province.name,
    )


def nominatable_provinces(
    provinces: Sequence[Province],
    candidates: Sequence[Senator],
    defeated_measures,
) -> List[Province]:
    vacant = vacant_provinces(provinces)
    return [
        province
        for province in vacant
        if needs_election_vote(province, vacant, candidates, defeated_measures)
    ] + [
        province
        for province in recallable_provinces(provinces)
        if remaining_candidates(province, candidates, defeated_measures)
    ]


def open_governorships(
    provinces: Sequence[Province],
    candidates: Sequence[Senator],
    defeated_measures,
) -> List[Province]:
    return [
        province
        for province in vacant_provinces(provinces)
        if remaining_candidates(province, candidates, defeated_measures)
    ]


def requires_consent(
    senator: Senator,
    province: Province,
    candidates: Sequence[Senator],
    defeated_measures,
) -> bool:
    # A governor who returned or was recalled this turn may not be sent out again
    # without his consent, unless no other eligible candidate remains (1.09.51)
    if not senator.has_status_item(Senator.StatusItem.RETURNED_GOVERNOR):
        return False
    return any(
        not candidate.has_status_item(Senator.StatusItem.RETURNED_GOVERNOR)
        for candidate in remaining_candidates(
            province, candidates, defeated_measures
        )
    )


def is_sole_candidate(
    province: Province,
    vacant: Sequence[Province],
    candidates: Sequence[Senator],
    defeated_measures,
) -> bool:
    remaining = remaining_candidates(province, candidates, defeated_measures)
    if len(remaining) != 1:
        return False
    sole = remaining[0]
    # The last candidate for two vacant provinces still needs a vote to decide
    # which one he takes (1.09.5)
    for other in vacant:
        if other.id == province.id:
            continue
        other_remaining = remaining_candidates(other, candidates, defeated_measures)
        if len(other_remaining) == 1 and other_remaining[0].id == sole.id:
            return False
    return True


def needs_election_vote(
    province: Province,
    vacant: Sequence[Province],
    candidates: Sequence[Senator],
    defeated_measures,
) -> bool:
    # Elections continue until a Governor is selected or there is only one
    # eligible candidate remaining (1.09.5)
    remaining = remaining_candidates(province, candidates, defeated_measures)
    if not remaining:
        return False
    return not is_sole_candidate(province, vacant, candidates, defeated_measures)
