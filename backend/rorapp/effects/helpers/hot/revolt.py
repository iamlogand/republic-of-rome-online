from rorapp.game_state.game_state_base import GameStateBase
from rorapp.models import Game, War


def rebel_unopposed(game_state: GameStateBase) -> bool:
    """Whether a Combat Phase is ending with no Senate attack on the rebel (1.11.36)."""

    return (
        game_state.game.phase == Game.Phase.COMBAT
        and game_state.game.sub_phase == Game.SubPhase.END
        and any(
            w.primary_rebel_id
            and w.status == War.Status.ACTIVE
            and not w.fought_land_battle
            for w in game_state.wars
        )
    )
