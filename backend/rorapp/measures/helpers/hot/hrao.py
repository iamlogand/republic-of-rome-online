from rorapp.helpers.hot.hrao import highest_ranking_senator
from rorapp.models import Senator


def recompute_hrao(state) -> None:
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
