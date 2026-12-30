from rorapp.helpers.hot.active_motion import has_unavailable_proposal
from rorapp.helpers.cold.proposal_available import (
    disbanded_numbers,
    LAND_BILL_REPEAL_SPONSOR_POP_REQUIRED,
    LAND_BILL_TYPES,
)
from rorapp.models import Measure
from rorapp.models.game import Game


def land_bill_repeal_proposal_available(game_state) -> bool:
    game: Game = game_state.game
    if has_unavailable_proposal(
        game_state.motions, game.turn, Measure.Type.REPEAL_LAND_BILL, {"bill_type": "II"}
    ) or has_unavailable_proposal(
        game_state.motions, game.turn, Measure.Type.REPEAL_LAND_BILL, {"bill_type": "III"}
    ):
        return False
    repealable_types = [
        bill_type
        for bill_type, effect, _ in LAND_BILL_TYPES
        if bill_type != "I" and game.count_effect(effect) > 0
    ]
    if not repealable_types:
        return False
    senators_in_rome = [
        s for s in game_state.senators if s.faction and s.alive and s.location == "Rome"
    ]
    for senator in senators_in_rome:
        for bill_type in repealable_types:
            if senator.popularity >= LAND_BILL_REPEAL_SPONSOR_POP_REQUIRED[bill_type]:
                return True
    return False


def raising_forces_proposal_available(game_state) -> bool:
    game: Game = game_state.game
    disbanded_legions, disbanded_fleets = disbanded_numbers(game_state)
    legions_in_pool = 25 - len(game_state.legions) - len(disbanded_legions)
    fleets_in_pool = 25 - len(game_state.fleets) - len(disbanded_fleets)
    return game.state_treasury >= 10 and legions_in_pool + fleets_in_pool > 0
