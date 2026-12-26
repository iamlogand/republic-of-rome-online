from rorapp.models import Senator


def get_consul_candidates_with_availability(senators) -> list:
    """Return all living faction senators with availability metadata for consul election (1.09.2)."""

    _title_reasons = {
        Senator.Title.ROME_CONSUL: "Currently a Rome Consul",
        Senator.Title.FIELD_CONSUL: "Currently a Field Consul",
        Senator.Title.DICTATOR: "Currently the Dictator",
        Senator.Title.PROCONSUL: "Currently a Proconsul",
    }

    result = []
    for s in sorted(
        (s for s in senators if s.alive and s.faction_id),
        key=lambda s: s.family_name,
    ):
        reasons = []
        if s.location != "Rome":
            reasons.append("Not in Rome")
        for title, reason in _title_reasons.items():
            if s.has_title(title):
                reasons.append(reason)
        result.append({
            "id": s.id,
            "object_class": "senator",
            "available": len(reasons) == 0,
            "reasons": reasons,
        })
    return result
