from typing import Optional

from rorapp.helpers.cold.hrao import set_hrao
from rorapp.measures.helpers.hot.hrao import recompute_hrao
from rorapp.models import Game, Log, Senator


def close_senate_on_presiding_magistrate_departure(
    game: Game, commander: Optional[Senator]
) -> None:
    if commander and commander.has_title(Senator.Title.PRESIDING_MAGISTRATE):
        for senator in Senator.objects.filter(game=game):
            if senator.has_title(Senator.Title.PRESIDING_MAGISTRATE):
                senator.remove_title(Senator.Title.PRESIDING_MAGISTRATE)
                senator.save()

        Log.create_object(
            game.id,
            f"Following the departure of {commander.display_name}, the presiding magistrate, the Senate meeting has closed.",
        )
        if commander.has_title(Senator.Title.HRAO):
            set_hrao(game.id)

        game.sub_phase = Game.SubPhase.END


def close_senate_for_departure(state, departing_senator: Senator) -> None:
    """Handle presiding magistrate departure on a projection: remove PM title,
    recompute HRAO, close the senate, and log."""
    if not departing_senator.has_title(Senator.Title.PRESIDING_MAGISTRATE):
        return

    for senator in state.senators:
        if senator.has_title(Senator.Title.PRESIDING_MAGISTRATE):
            senator.remove_title(Senator.Title.PRESIDING_MAGISTRATE)

    state.log_messages.append(
        f"Following the departure of {departing_senator.display_name}, "
        f"the presiding magistrate, the Senate meeting has closed."
    )

    if departing_senator.has_title(Senator.Title.HRAO):
        recompute_hrao(state)
        new_hrao = next(
            (s for s in state.senators if s.has_title(Senator.Title.HRAO)),
            None,
        )
        if new_hrao:
            faction = next(
                (f for f in state.factions if f.id == new_hrao.faction_id),
                None,
            )
            if faction:
                state.log_messages.append(
                    f"{new_hrao.display_name} of {faction.display_name} became HRAO"
                )

    state.game.sub_phase = state.game.SubPhase.END
