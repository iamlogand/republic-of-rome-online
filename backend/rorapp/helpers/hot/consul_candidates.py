from itertools import combinations
from typing import List, Tuple

from rorapp.helpers.hot.measure import canonical_parameters
from rorapp.models import Measure, Senator


def get_eligible_consul_pairs(
    senators, defeated_measures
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
    defeated_consul_id_pairs = set()
    for m in defeated_measures:
        if m.type == Measure.Type.ELECT_CONSULS:
            cp = canonical_parameters(m)
            c1 = cp.get("consul_1")
            c2 = cp.get("consul_2")
            if c1 is not None and c2 is not None:
                defeated_consul_id_pairs.add(frozenset([c1, c2]))
    return [
        pair
        for pair in combinations(candidates, 2)
        if frozenset(s.id for s in pair) not in defeated_consul_id_pairs
    ]
