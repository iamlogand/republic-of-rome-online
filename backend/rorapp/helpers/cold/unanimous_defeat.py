from rorapp.helpers.hot.hrao import highest_ranking_senator
from rorapp.models import Log, Senator


def do_step_down(game_id: int, presiding_magistrate: Senator, senators: list) -> None:
    was_presiding_magistrate = presiding_magistrate.has_title(
        Senator.Title.PRESIDING_MAGISTRATE
    )
    presiding_magistrate.remove_title(Senator.Title.PRESIDING_MAGISTRATE)
    presiding_magistrate.remove_status_item(Senator.StatusItem.UNANIMOUSLY_DEFEATED)
    presiding_magistrate.add_status_item(Senator.StatusItem.STEPPED_DOWN)
    presiding_magistrate.save()

    if not was_presiding_magistrate:
        return

    candidates = [
        s
        for s in senators
        if s.id != presiding_magistrate.id
        and s.faction_id
        and s.alive
        and s.location == "Rome"
    ]
    next_presiding_magistrate = highest_ranking_senator(
        candidates, exclude_stepped_down=True
    )
    if not next_presiding_magistrate:
        return

    next_presiding_magistrate.add_title(Senator.Title.PRESIDING_MAGISTRATE)
    next_presiding_magistrate.save()

    Log.create_object(
        game_id,
        f"{next_presiding_magistrate.display_name} took over as Presiding Magistrate.",
    )
