from typing import List, Optional, Sequence, Tuple

from rorapp.helpers.hrao import MAJOR_OFFICES
from rorapp.models import Measure, Province, Senator

PROPOSAL_PREFIX = "Elect governor of "
PROPOSAL_PREFIX_PLURAL = "Elect governors of "
PAIR_SEPARATOR = " and "


def format_governor_proposal(pairings: Sequence[Tuple[Province, Senator]]) -> str:
    ordered = sorted(pairings, key=lambda pair: pair[0].name)
    body = PAIR_SEPARATOR.join(
        format_governor_pair(province.name, senator) for province, senator in ordered
    )
    prefix = PROPOSAL_PREFIX if len(ordered) == 1 else PROPOSAL_PREFIX_PLURAL
    return f"{prefix}{body}"


def format_governor_pair(province_name: str, senator: Senator) -> str:
    return f"{province_name}: {senator.display_name}"


def is_defeated_governor_pairing(
    province_id: int, senator_id: int, defeated_proposals
) -> bool:
    """Check if a single-pairing governor proposal for this province/senator was defeated.

    A defeated joint motion does not rule out its individual pairings (1.09.131),
    so only single-pairing proposals are checked here.
    """
    from rorapp.helpers.active_motion import has_single_measure_proposal

    return has_single_measure_proposal(
        defeated_proposals,
        Measure.Type.ELECT_GOVERNOR,
        {"pairings": [{"province": province_id, "senator": senator_id}]},
    )


def holds_major_office(senator: Senator) -> bool:
    return any(senator.has_title(title) for title in MAJOR_OFFICES)


def governor_candidates(senators: Sequence[Senator]) -> List[Senator]:
    # The Senate fills a governorship from its membership in Rome, and the holder
    # of a Major Office may not be proposed as a Governor (1.09.5)
    return sorted(
        [
            senator
            for senator in senators
            if senator.alive
            and senator.location == "Rome"
            and not holds_major_office(senator)
            and not senator.has_status_item(Senator.StatusItem.NAMED_IN_PROPOSAL)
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
    defeated_proposals,
) -> List[Senator]:
    return [
        senator
        for senator in candidates
        if not is_defeated_governor_pairing(province.id, senator.id, defeated_proposals)
    ]


def recallable_provinces(provinces: Sequence[Province]) -> List[Province]:
    # A governor may not be recalled on the turn he was elected (1.09.52)
    return sorted(
        [
            province
            for province in provinces
            if province.governor_id is not None and not province.recently_elected
        ],
        key=lambda province: province.name,
    )


def nominatable_provinces(
    provinces: Sequence[Province],
    candidates: Sequence[Senator],
    defeated_proposals,
) -> List[Province]:
    vacant = vacant_provinces(provinces)
    return [
        province
        for province in vacant
        if needs_election_vote(province, vacant, candidates, defeated_proposals)
    ] + [
        province
        for province in recallable_provinces(provinces)
        if remaining_candidates(province, candidates, defeated_proposals)
    ]


def open_governorships(
    provinces: Sequence[Province],
    candidates: Sequence[Senator],
    defeated_proposals,
) -> List[Province]:
    return [
        province
        for province in vacant_provinces(provinces)
        if remaining_candidates(province, candidates, defeated_proposals)
    ]


def requires_consent(
    senator: Senator,
    province: Province,
    candidates: Sequence[Senator],
    defeated_proposals,
) -> bool:
    # A governor who returned or was recalled this turn may not be sent out again
    # without his consent, unless no other eligible candidate remains (1.09.51)
    if not senator.has_status_item(Senator.StatusItem.RETURNED_GOVERNOR):
        return False
    return any(
        not candidate.has_status_item(Senator.StatusItem.RETURNED_GOVERNOR)
        for candidate in remaining_candidates(
            province, candidates, defeated_proposals
        )
    )


def governor_consent_pending(
    proposal: str, senators: Sequence[Senator], faction_id: int
) -> bool:
    return (proposal.startswith(PROPOSAL_PREFIX) or proposal.startswith(PROPOSAL_PREFIX_PLURAL)) and any(
        senator.faction_id == faction_id
        and senator.has_status_item(Senator.StatusItem.CONSENT_REQUIRED)
        for senator in senators
    )


def is_sole_candidate(
    province: Province,
    vacant: Sequence[Province],
    candidates: Sequence[Senator],
    defeated_proposals,
) -> bool:
    remaining = remaining_candidates(province, candidates, defeated_proposals)
    if len(remaining) != 1:
        return False
    sole = remaining[0]
    # The last candidate for two vacant provinces still needs a vote to decide
    # which one he takes (1.09.5)
    for other in vacant:
        if other.id == province.id:
            continue
        other_remaining = remaining_candidates(other, candidates, defeated_proposals)
        if len(other_remaining) == 1 and other_remaining[0].id == sole.id:
            return False
    return True


def needs_election_vote(
    province: Province,
    vacant: Sequence[Province],
    candidates: Sequence[Senator],
    defeated_proposals,
) -> bool:
    # Elections continue until a Governor is selected or there is only one
    # eligible candidate remaining (1.09.5)
    remaining = remaining_candidates(province, candidates, defeated_proposals)
    if not remaining:
        return False
    return not is_sole_candidate(province, vacant, candidates, defeated_proposals)


def governor_field_name(province_name: str) -> str:
    return f"Governor for {province_name}"
