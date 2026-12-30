from typing import List

import rorapp.measures.meta.measure_available_reasons as R
from rorapp.models import Senator


def commander_ineligibility_reasons(
    senator: Senator,
    master_of_horse_exists: bool,
    field_consul_in_rome: bool,
) -> List[str]:
    """Return reasons a senator cannot be selected as a military commander.

    Shared by DeployForcesMeasure and ReplaceProconsulMeasure.
    """
    reasons: List[str] = []
    if senator.location != "Rome":
        reasons.append(R.NOT_IN_ROME)
    is_consul_or_dictator = (
        senator.has_title(Senator.Title.ROME_CONSUL)
        or senator.has_title(Senator.Title.FIELD_CONSUL)
        or senator.has_title(Senator.Title.DICTATOR)
    )
    if not is_consul_or_dictator:
        reasons.append(R.NOT_CONSUL_OR_DICTATOR)
    if senator.has_title(Senator.Title.DICTATOR) and not master_of_horse_exists:
        reasons.append(R.NO_MASTER_OF_HORSE)
    if senator.has_title(Senator.Title.ROME_CONSUL) and field_consul_in_rome:
        reasons.append(R.FIELD_CONSUL_MUST_DEPLOY_FIRST)
    return reasons
