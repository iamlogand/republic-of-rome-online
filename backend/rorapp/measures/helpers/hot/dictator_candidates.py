from rorapp.helpers.hot.senator_options import get_senator_options_with_availability
from rorapp.models import Senator


_TITLE_REASONS = {
    Senator.Title.ROME_CONSUL: "Currently a Rome Consul",
    Senator.Title.FIELD_CONSUL: "Currently a Field Consul",
    Senator.Title.PROCONSUL: "Currently a Proconsul",
}


def get_dictator_candidates_with_availability(senators, defeated_senator_ids: set) -> list:
    """Return all living faction senators with availability metadata for dictator election."""

    def ineligibility_reasons(s):
        reasons = []
        if s.location != "Rome":
            reasons.append("Not in Rome")
        for title, reason in _TITLE_REASONS.items():
            if s.has_title(title):
                reasons.append(reason)
        if s.id in defeated_senator_ids:
            reasons.append("Previously defeated as a candidate")
        return reasons

    return get_senator_options_with_availability(senators, ineligibility_reasons)
