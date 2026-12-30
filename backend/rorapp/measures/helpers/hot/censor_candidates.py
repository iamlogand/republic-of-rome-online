from rorapp.helpers.hot.censor_candidates import get_eligible_censor_candidates
from rorapp.helpers.hot.senator_options import get_senator_options_with_availability
from rorapp.models import Senator


_TITLE_REASONS = {
    Senator.Title.ROME_CONSUL: "Currently a Rome Consul",
    Senator.Title.FIELD_CONSUL: "Currently a Field Consul",
    Senator.Title.DICTATOR: "Currently the Dictator",
    Senator.Title.MASTER_OF_HORSE: "Currently the Master of Horse",
    Senator.Title.PROCONSUL: "Currently a Proconsul",
}


def get_censor_candidates_with_availability(senators, defeated_senator_ids: set) -> list:
    """Return all living faction senators with availability metadata for censor election."""
    candidates, is_fallback = get_eligible_censor_candidates(senators)

    def ineligibility_reasons(s):
        reasons = []
        if s.location != "Rome":
            reasons.append("Not in Rome")
        elif s not in candidates:
            if not is_fallback and not s.has_title(Senator.Title.PRIOR_CONSUL):
                reasons.append("Not a prior consul")
            for title, reason in _TITLE_REASONS.items():
                if s.has_title(title):
                    reasons.append(reason)
        if s.id in defeated_senator_ids:
            reasons.append("Previously defeated as a candidate")
        return reasons

    return get_senator_options_with_availability(senators, ineligibility_reasons)
