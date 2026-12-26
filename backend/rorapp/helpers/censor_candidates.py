from typing import List
from rorapp.helpers.senator_options import get_senator_options_with_availability
from rorapp.models import Senator

# Major offices that disqualify a senator from being Censor (Censor itself is exempt)
_DISQUALIFYING_OFFICES = [
    Senator.Title.ROME_CONSUL,
    Senator.Title.FIELD_CONSUL,
    Senator.Title.PROCONSUL,
]


def _holds_disqualifying_office(senator: Senator) -> bool:
    return any(senator.has_title(t) for t in _DISQUALIFYING_OFFICES)


def get_eligible_censor_candidates(senators) -> tuple[List[Senator], bool]:
    """
    Return (candidates, is_fallback) per §1.09.4.

    Primary pool: alive, in Rome, has faction, prior consul, no disqualifying major office.
    Fallback pool (if primary empty): alive, in Rome, has faction.

    is_fallback=True means the fallback (open election) is in use.
    """
    in_rome = [s for s in senators if s.alive and s.location == "Rome" and s.faction_id]

    primary = [
        s
        for s in in_rome
        if s.has_title(Senator.Title.PRIOR_CONSUL)
        and not _holds_disqualifying_office(s)
    ]

    if primary:
        return primary, False
    return in_rome, True


_TITLE_REASONS = {
    Senator.Title.ROME_CONSUL: "Currently a Rome Consul",
    Senator.Title.FIELD_CONSUL: "Currently a Field Consul",
    Senator.Title.PROCONSUL: "Currently a Proconsul",
}


def get_censor_candidates_with_availability(senators, defeated_senator_ids: set) -> list:
    """Return all living faction senators with availability metadata for censor election."""
    in_rome = [s for s in senators if s.alive and s.faction_id and s.location == "Rome"]
    primary = [
        s
        for s in in_rome
        if s.has_title(Senator.Title.PRIOR_CONSUL) and not _holds_disqualifying_office(s)
    ]
    is_fallback = len(primary) == 0

    def ineligibility_reasons(s):
        reasons = []
        if s.location != "Rome":
            reasons.append("Not in Rome")
        elif not is_fallback:
            if not s.has_title(Senator.Title.PRIOR_CONSUL):
                reasons.append("Not a prior consul")
            for title, reason in _TITLE_REASONS.items():
                if s.has_title(title):
                    reasons.append(reason)
        if s.id in defeated_senator_ids:
            reasons.append("Previously defeated as a candidate")
        return reasons

    return get_senator_options_with_availability(senators, ineligibility_reasons)
