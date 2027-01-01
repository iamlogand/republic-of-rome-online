from typing import Iterable

from rorapp.helpers.hot.game_data import load_statesmen
from rorapp.models import Senator


def get_effective_loyalty(senator: Senator, senators: Iterable[Senator]) -> int:
    """Return loyalty after any opposed statesman in the same faction (1.07.411)."""
    if not senator.statesman_name or not senator.faction_id:
        return senator.loyalty
    statesman: dict = next(
        (v for v in load_statesmen().values() if v["code"] == senator.code), {}
    )
    opponent_codes = statesman.get("loyalty_modifiers", [])
    opposed = any(
        s.faction_id == senator.faction_id and s.code in opponent_codes
        for s in senators
    )
    return statesman["modified_loyalty"] if opposed else senator.loyalty
