from typing import List

from rorapp.helpers.hot.hrao import MAJOR_OFFICES
from rorapp.models import Senator

# Major offices that disqualify a senator from being Censor (Censor itself is exempt)
_DISQUALIFYING_OFFICES = [t for t in MAJOR_OFFICES if t != Senator.Title.CENSOR]


def holds_disqualifying_office(senator: Senator) -> bool:
    return any(senator.has_title(t) for t in _DISQUALIFYING_OFFICES)


def get_eligible_censor_candidates(senators) -> tuple[List[Senator], bool]:
    """
    Return (candidates, is_fallback) per §1.09.4.

    Primary pool: alive, in Rome, has faction, prior consul, no disqualifying major office.
    Fallback pool (if primary empty): alive, in Rome, has faction, no disqualifying major office.

    is_fallback=True means the fallback (open election) is in use.
    """
    in_rome = [s for s in senators if s.alive and s.location == "Rome" and s.faction_id]

    without_office = [s for s in in_rome if not holds_disqualifying_office(s)]
    primary = [s for s in without_office if s.has_title(Senator.Title.PRIOR_CONSUL)]

    if primary:
        return primary, False
    # With no one free of office, the election is open to all in Rome (1.09.4)
    return without_office or in_rome, True
