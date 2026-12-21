from itertools import combinations
from typing import List, Tuple

from rorapp.models import Senator


def get_consul_candidates_with_availability(senators, defeated_proposals) -> list:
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


def get_eligible_consul_pairs(
    senators, defeated_proposals
) -> List[Tuple[Senator, Senator]]:
    """Return every pair of senators that may still be nominated as Consuls (1.09.2)."""

    candidates = sorted(
        (
            s
            for s in senators
            if s.faction_id
            and s.alive
            and s.location == "Rome"
            and not s.has_title(Senator.Title.ROME_CONSUL)
            and not s.has_title(Senator.Title.FIELD_CONSUL)
            and not s.has_title(Senator.Title.DICTATOR)
            and not s.has_title(Senator.Title.PROCONSUL)
        ),
        key=lambda s: s.family_name,
    )
    defeated = {
        tuple(sorted(p[len("Elect consuls ") :].split(" and ")))
        for p in defeated_proposals
        if p.startswith("Elect consuls ")
    }
    return [
        pair
        for pair in combinations(candidates, 2)
        if tuple(sorted(s.display_name for s in pair)) not in defeated
    ]
