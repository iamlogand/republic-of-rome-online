from rorapp.helpers.hot.hrao import (  # noqa: F401 — re-exported
    MAJOR_OFFICES,
    assign_hrao_titles,
    highest_ranking_senator,
    rank_key,
)
from rorapp.models import Log, Senator


def set_hrao(
    game_id: int,
    *,
    recalculate_hrao: bool = True,
    transfer_presiding_magistrate: bool = False,
) -> None:
    senators = list(Senator.objects.filter(game_id=game_id).select_related("faction"))
    previous = {s.id: s.titles.copy() for s in senators}
    message = assign_hrao_titles(
        senators,
        recalculate_hrao=recalculate_hrao,
        transfer_presiding_magistrate=transfer_presiding_magistrate,
    )
    for senator in senators:
        if senator.titles != previous[senator.id]:
            senator.save(update_fields=["titles"])
    if message:
        Log.create_object(game_id, message)
