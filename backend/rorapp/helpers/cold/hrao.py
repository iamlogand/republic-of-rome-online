from rorapp.helpers.hot.hrao import (  # noqa: F401 — re-exported
    MAJOR_OFFICES,
    highest_ranking_senator,
    rank_key,
)
from rorapp.models import Faction, Game, Log, Senator


def set_hrao(game_id: int, log_presiding_magistrate: bool = False) -> None:

    game = Game.objects.get(id=game_id)
    senators = list(
        Senator.objects.filter(
            game=game_id, faction__isnull=False, alive=True, location="Rome"
        )
    )

    selected_hrao = highest_ranking_senator(senators)
    if not selected_hrao:
        return

    previous_hraos = Senator.objects.filter(
        game=game_id, titles__contains=[Senator.Title.HRAO.value]
    )
    for previous_hrao in previous_hraos:
        if previous_hrao == selected_hrao:
            return
        previous_hrao.remove_title(Senator.Title.HRAO)
        previous_hrao.save()

    selected_hrao.add_title(Senator.Title.HRAO)
    selected_hrao.save()

    if selected_hrao.faction:
        faction = Faction.objects.get(game=game_id, id=selected_hrao.faction.id)
        message = f"{selected_hrao.display_name} of {faction.display_name} became HRAO"
        message += " and presiding magistrate." if log_presiding_magistrate else "."
        Log.create_object(
            game.id,
            message,
        )
