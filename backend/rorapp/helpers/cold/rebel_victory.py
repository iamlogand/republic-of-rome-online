from typing import Optional

from django.utils.timezone import now

from rorapp.helpers.cold.rebel_end_game import other_active_wars, start_rebel_end_game
from rorapp.models import Game, Log, Senator, War


def get_primary_rebel(game_id: int) -> Optional[Senator]:
    return (
        Senator.objects.filter(
            game=game_id,
            faction__isnull=False,
            revolts__status=War.Status.ACTIVE,
        )
        .select_related("faction")
        .first()
    )


def resolve_rebel_victory(game: Game, rebel: Senator, account: str, coup: bool) -> None:
    assert rebel.faction is not None
    # His revolt stops being an Active War once he has won (1.11.3)
    active_wars = other_active_wars(game.id).count()
    if active_wars < 4:
        game.finished_on = now()
        game.save()
        Log.create_object(
            game.id, f"Game over! {account}, so {rebel.faction.display_name} wins."
        )
        return
    # All players lose if 4 or more Active Wars remain (1.12.3)
    Log.create_object(
        game.id,
        f"{account}, but he must reduce the {active_wars} ongoing wars to 3 to win "
        "the game.",
    )
    start_rebel_end_game(game, rebel, coup)
