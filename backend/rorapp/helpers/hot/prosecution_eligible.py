from typing import List
from rorapp.helpers.hot.measure import canonical_parameters
from rorapp.models import Measure, Senator


def get_minor_prosecution_reasons(
    senator: Senator, defeated_measures
) -> List[str]:
    """Return the list of valid minor prosecution reasons for a senator."""
    reasons = []
    if senator.has_status_item(Senator.StatusItem.MAJOR_CORRUPT):
        reasons.append("corruption in office")
    if senator.has_status_item(Senator.StatusItem.CORRUPT):
        reasons.append("provincial corruption")
    for concession in senator.get_corrupt_concessions():
        formatted = f"corruption via {concession.value} concession"
        if formatted not in reasons:
            reasons.append(formatted)

    failed_reasons = set()
    for m in defeated_measures:
        if m.type == Measure.Type.MINOR_PROSECUTION:
            if canonical_parameters(m).get("accused") == senator.id:
                failed_reasons.add(canonical_parameters(m).get("reason", ""))

    return [r for r in reasons if r not in failed_reasons]


def has_minor_prosecution_target(
    senators: List[Senator], defeated_measures, censor_id: int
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
        if get_minor_prosecution_reasons(senator, defeated_measures):
            return True
    return False


def has_major_prosecution_target(
    senators: List[Senator], defeated_measures, censor_id: int
) -> bool:
    """Return True if at least one senator is eligible to be accused in a major prosecution."""
    defeated_accused_ids = set()
    for m in defeated_measures:
        if m.type in (Measure.Type.MAJOR_PROSECUTION, Measure.Type.SPECIAL_MAJOR_PROSECUTION):
            accused = canonical_parameters(m).get("accused")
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
