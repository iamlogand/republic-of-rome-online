from rorapp.models import Senator


def deploying_forces_proposal_available(game_state) -> bool:
    consul_available = any(
        s
        for s in game_state.senators
        if s.faction
        and s.alive
        and s.location == "Rome"
        and (
            s.has_title(Senator.Title.ROME_CONSUL)
            or s.has_title(Senator.Title.FIELD_CONSUL)
        )
    )
    dictator_available = any(
        s
        for s in game_state.senators
        if s.faction
        and s.alive
        and s.location == "Rome"
        and s.has_title(Senator.Title.DICTATOR)
    )
    master_of_horse_exists = any(
        s for s in game_state.senators if s.has_title(Senator.Title.MASTER_OF_HORSE)
    )
    if not consul_available and not (dictator_available and master_of_horse_exists):
        return False
    available_legions = [l for l in game_state.legions if l.campaign is None]
    available_fleets = [f for f in game_state.fleets if f.campaign is None]
    return bool(available_legions or available_fleets)
