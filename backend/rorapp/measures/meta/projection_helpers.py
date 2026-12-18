from rorapp.game_state.game_state_projection import GameStateProjection
from rorapp.helpers.hrao import highest_ranking_senator
from rorapp.models import Senator


def recompute_hrao(state: GameStateProjection) -> None:
    """Recalculate the HRAO title on projection senators."""
    eligible = [
        s
        for s in state.senators
        if s.faction_id and s.alive and s.location == "Rome"
    ]
    new_hrao = highest_ranking_senator(eligible)
    if not new_hrao:
        return
    for s in state.senators:
        if s.has_title(Senator.Title.HRAO) and s.id != new_hrao.id:
            s.remove_title(Senator.Title.HRAO)
    new_hrao.add_title(Senator.Title.HRAO)


def close_senate_for_departure(
    state: GameStateProjection, departing_senator: Senator
) -> None:
    """Handle presiding magistrate departure: remove PM title,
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
