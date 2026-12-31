from rorapp.helpers.hot.censor_candidates import holds_disqualifying_office
from rorapp.helpers.hot.senator_options import get_senator_options_with_availability
from rorapp.models import Senator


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
        if s.has_title(Senator.Title.PRIOR_CONSUL) and not holds_disqualifying_office(s)
    ]
    is_fallback = len(primary) == 0

    def ineligibility_reasons(s):
        reasons = []
        if s.location != "Rome":
            reasons.append("Not in Rome")
        elif not is_fallback:
            if not s.has_title(Senator.Title.PRIOR_CONSUL):
                reasons.append("Not a Prior Consul")
            for title, reason in _TITLE_REASONS.items():
                if s.has_title(title):
                    reasons.append(reason)
        if s.id in defeated_senator_ids:
            reasons.append("Previously defeated as a candidate")
        return reasons

    return get_senator_options_with_availability(senators, ineligibility_reasons)
