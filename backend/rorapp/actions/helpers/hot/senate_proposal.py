from rorapp.helpers.hot.active_motion import has_active_proposal
from rorapp.models import Game


def senate_open_for_proposals(game_state, *sub_phases) -> bool:
    return (
        game_state.game.phase == Game.Phase.SENATE
        and game_state.game.sub_phase in sub_phases
        and not has_active_proposal(game_state.motions)
    )
