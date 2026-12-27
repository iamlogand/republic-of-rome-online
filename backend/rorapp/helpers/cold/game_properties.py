from typing import TYPE_CHECKING, List

from rorapp.classes.concession import Concession
from rorapp.classes.game_effect_item import GameEffect
from rorapp.helpers.cold.active_motion import get_defeated_measures
from rorapp.helpers.hot.measure import canonical_parameters
from rorapp.models.measure import Measure
from rorapp.models.war import War

if TYPE_CHECKING:
    from rorapp.models.game import Game


def is_military_crisis(game: "Game") -> bool:
    active_wars = game.wars.filter(status=War.Status.ACTIVE)
    return active_wars.count() >= 3 or any(
        w.land_strength + w.naval_strength >= 20 for w in active_wars
    )


def get_famine_severity(game: "Game") -> int:
    return game.wars.filter(famine=True).exclude(
        status=War.Status.DEFEATED
    ).count() + game.count_effect(GameEffect.DROUGHT)


def get_available_concessions(game: "Game") -> List[str]:
    defeated = get_defeated_measures(game)
    awarded_concessions = {
        canonical_parameters(m).get("concession")
        for m in defeated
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
