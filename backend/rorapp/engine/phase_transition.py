from django.db import transaction

from rorapp.engine.tick import tick
from rorapp.helpers.cold.active_motion import clear_unsubmitted_motions
from rorapp.models.available_action import AvailableAction
from rorapp.models.game import Game
from rorapp.models.senator import Senator

PHASE_ORDER = [
    Game.Phase.MORTALITY,
    Game.Phase.REVENUE,
    Game.Phase.FORUM,
    Game.Phase.POPULATION,
    Game.Phase.SENATE,
    Game.Phase.COMBAT,
    Game.Phase.REVOLUTION,
]


def _get_next_phase(game: Game) -> Game.Phase:
    if game.phase in (Game.Phase.REVOLUTION, Game.Phase.INITIAL):
        return Game.Phase.MORTALITY
    if game.phase is None:
        raise ValueError(f"Game {game.id} has no phase")
    current_index = PHASE_ORDER.index(Game.Phase(game.phase))
    return PHASE_ORDER[current_index + 1]


@transaction.atomic
def advance_to_next_phase(game_id: int) -> tuple[Game, Game.Phase]:
    """
    Advance the game to the next phase, execute effects, and return
    (refreshed game, the phase it was advanced to before effects ran).
    """
    game = Game.objects.get(id=game_id)

    next_phase = _get_next_phase(game)

    if game.phase == Game.Phase.SENATE:
        clear_unsubmitted_motions(game)

    if game.phase == Game.Phase.REVOLUTION:
        game.turn += 1

    AvailableAction.objects.filter(game=game).delete()

    game.factions.update(status_items=[])
    Senator.objects.filter(game=game).update(status_items=[])

    game.phase = next_phase
    game.sub_phase = Game.SubPhase.START
    game.save()

    tick(game_id)

    game.refresh_from_db()
    return game, next_phase
