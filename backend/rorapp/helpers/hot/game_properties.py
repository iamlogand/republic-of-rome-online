from typing import List

from rorapp.classes.concession import Concession
from rorapp.classes.game_effect_item import GameEffect
from rorapp.helpers.hot.active_motion import has_defeated_measure
from rorapp.helpers.hot.measure import canonical_parameters
from rorapp.models.measure import Measure
from rorapp.models.war import War


def get_famine_severity(wars: List[War], game) -> int:
    """Count wars with famine plus drought effects. Operates on in-memory data."""
    famine_count = sum(
        1 for w in wars if w.famine and w.status != War.Status.DEFEATED
    )
    return famine_count + game.count_effect(GameEffect.DROUGHT)


def get_available_concessions(
    game, defeated_measures: List[Measure]
) -> List[str]:
    """Return concession names available to be awarded.

    Uses the pre-computed defeated_measures list instead of querying the DB.
    """
    awarded_concessions = {
        canonical_parameters(m).get("concession")
        for m in defeated_measures
        if m.type == Measure.Type.AWARD_CONCESSION
    }
    result = []
    for concession in game.concessions:
        if concession in awarded_concessions:
            continue
        if concession == Concession.LAND_COMMISSIONER.value:
            no_active_bills = (
                game.count_effect(GameEffect.LAND_BILL_1) == 0
                and game.count_effect(GameEffect.LAND_BILL_2) == 0
                and game.count_effect(GameEffect.LAND_BILL_3) == 0
            )
            if no_active_bills:
                continue
        result.append(concession)
    return result
