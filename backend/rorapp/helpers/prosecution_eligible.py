from typing import List
from rorapp.models import Measure, Senator


def get_minor_prosecution_reasons(
    senator: Senator, defeated_proposals
) -> List[str]:
    """Return the list of valid minor prosecution reasons for a senator."""
    reasons = []
    if senator.has_status_item(Senator.StatusItem.MAJOR_CORRUPT):
        reasons.append("corruption in office")
    for concession in senator.get_corrupt_concessions():
        formatted = f"corruption via {concession.value} concession"
        if formatted not in reasons:
            reasons.append(formatted)

    failed_reasons = set()
    for sig in defeated_proposals:
        for (mtype, frozen_params) in sig:
            if mtype == Measure.Type.MINOR_PROSECUTION:
                params = dict(frozen_params)
                if params.get("accused") == senator.id:
                    failed_reasons.add(params.get("reason", ""))

    return [r for r in reasons if r not in failed_reasons]


def has_minor_prosecution_target(
    senators: List[Senator], defeated_proposals, censor_id: int
) -> bool:
    """Return True if at least one senator is eligible to be accused in a minor prosecution."""
    for senator in senators:
        if not (
            senator.alive
            and senator.location == "Rome"
            and senator.faction
            and senator.id != censor_id
        ):
            continue
        if get_minor_prosecution_reasons(senator, defeated_proposals):
            return True
    return False


def has_major_prosecution_target(
    senators: List[Senator], defeated_proposals, censor_id: int
) -> bool:
    """Return True if at least one senator is eligible to be accused in a major prosecution."""
    defeated_accused_ids = set()
    for sig in defeated_proposals:
        for (mtype, frozen_params) in sig:
            if mtype in (Measure.Type.MAJOR_PROSECUTION, Measure.Type.SPECIAL_MAJOR_PROSECUTION):
                params = dict(frozen_params)
                accused = params.get("accused")
                if accused is not None:
                    defeated_accused_ids.add(accused)

    for senator in senators:
        if not (
            senator.alive
            and senator.location == "Rome"
            and senator.faction
            and senator.id != censor_id
        ):
            continue
        if senator.has_status_item(Senator.StatusItem.MAJOR_CORRUPT) and senator.id not in defeated_accused_ids:
            return True
    return False
