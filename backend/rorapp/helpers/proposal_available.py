from typing import List, Tuple

from rorapp.classes.faction_status_item import FactionStatusItem
from rorapp.classes.game_effect_item import GameEffect
from rorapp.helpers.active_motion import (
    get_defeated_proposals,
    get_disbanded_numbers,
    has_defeated_proposal,
    has_unavailable_proposal,
    is_consul_for_life_proposed,
)
from rorapp.helpers.consul_for_life import (
    get_consul_for_life,
    get_eligible_consul_for_life_candidates,
)
from rorapp.helpers.game_data import load_land_bills
from rorapp.helpers.governor_election import (
    governor_candidates,
    nominatable_provinces,
)
from rorapp.models import Measure, Senator
from rorapp.models.game import Game


def _defeated_proposals(game_state) -> List[str]:
    """Get defeated proposals from Projection attribute or query."""
    if hasattr(game_state, "defeated_proposals"):
        return game_state.defeated_proposals
    return get_defeated_proposals(game_state.game)


def _disbanded_numbers(game_state) -> Tuple[List[int], List[int]]:
    """Get disbanded unit numbers from Projection attributes or query."""
    if hasattr(game_state, "disbanded_legion_numbers"):
        return game_state.disbanded_legion_numbers, game_state.disbanded_fleet_numbers
    return get_disbanded_numbers(game_state.game)


def _consul_for_life_proposed(game_state) -> bool:
    """Check if consul for life was proposed from Projection attribute or query."""
    if hasattr(game_state, "consul_for_life_proposed"):
        return game_state.consul_for_life_proposed
    return is_consul_for_life_proposed(game_state.game)

_LAND_BILLS = load_land_bills()


def consular_election_proposal_available(game_state) -> bool:
    return not any(
        s.has_status_item(Senator.StatusItem.INCOMING_CONSUL)
        for s in game_state.senators
    )


def censor_election_proposal_available(game_state) -> bool:
    return not any(
        f.has_status_item(FactionStatusItem.CALLED_TO_VOTE) for f in game_state.factions
    )


def dictator_election_proposal_available(game_state) -> bool:
    return censor_election_proposal_available(game_state)


def consul_for_life_proposal_available(game_state) -> bool:
    if _consul_for_life_proposed(game_state):
        return False
    if get_consul_for_life(game_state.senators) is not None:
        return False
    if any(
        f.has_status_item(FactionStatusItem.CALLED_TO_VOTE)
        for f in game_state.factions
    ):
        return False
    return bool(get_eligible_consul_for_life_candidates(game_state.senators))


def governor_election_proposal_available(game_state) -> bool:
    if any(
        f.has_status_item(FactionStatusItem.CALLED_TO_VOTE) for f in game_state.factions
    ):
        return False
    return bool(
        nominatable_provinces(
            game_state.provinces,
            governor_candidates(game_state.senators),
            _defeated_proposals(game_state),
        )
    )


def awarding_concession_proposal_available(game_state) -> bool:
    return len(game_state.game.available_concessions) > 0


def raising_forces_proposal_available(game_state) -> bool:
    game: Game = game_state.game
    disbanded_legions, disbanded_fleets = _disbanded_numbers(game_state)
    legions_in_pool = 25 - len(game_state.legions) - len(disbanded_legions)
    fleets_in_pool = 25 - len(game_state.fleets) - len(disbanded_fleets)
    return game.state_treasury >= 10 and legions_in_pool + fleets_in_pool > 0


def disbanding_forces_proposal_available(game_state) -> bool:
    # Only units in the reserve forces may be disbanded, and a unit raised this
    # senate phase may not be disbanded in the same senate phase (1.09.63)
    return any(
        l.campaign_id is None and not l.recently_raised for l in game_state.legions
    ) or any(f.campaign_id is None and not f.recently_raised for f in game_state.fleets)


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


def recalling_forces_proposal_available(game_state) -> bool:
    proconsul_ids = [
        s.id for s in game_state.senators if s.has_title(Senator.Title.PROCONSUL)
    ]
    recallable_campaigns = [
        c
        for c in game_state.campaigns
        if not c.land_victory
        and not c.rebel_army
        and (c.commander_id is None or c.commander_id in proconsul_ids)
        and not c.recently_deployed
        and not c.recently_reinforced
    ]
    return bool(recallable_campaigns)


def reinforcing_proconsul_proposal_available(game_state) -> bool:
    reinforceable_campaigns = [
        c
        for c in game_state.campaigns
        if not c.land_victory
        and not c.rebel_army
        and c.commander is not None
        and not c.recently_deployed
    ]
    if not reinforceable_campaigns:
        return False
    available_legions = [l for l in game_state.legions if l.campaign is None]
    available_fleets = [f for f in game_state.fleets if f.campaign is None]
    return bool(available_legions or available_fleets)


def replacing_proconsul_proposal_available(game_state) -> bool:
    proconsul_ids = [
        s.id for s in game_state.senators if s.has_title(Senator.Title.PROCONSUL)
    ]
    replaceable_campaigns = [
        c
        for c in game_state.campaigns
        if not c.land_victory
        and not c.rebel_army
        and c.commander_id is not None
        and c.commander_id in proconsul_ids
        and not c.recently_deployed
        and not c.recently_reinforced
    ]
    if not replaceable_campaigns:
        return False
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
    return bool(consul_available or (dictator_available and master_of_horse_exists))


LAND_BILL_EFFECT = {
    "I": GameEffect.LAND_BILL_1,
    "II": GameEffect.LAND_BILL_2,
    "III": GameEffect.LAND_BILL_3,
}

LAND_BILL_TYPES = [
    (bill_type, LAND_BILL_EFFECT[bill_type], data["max_count"])
    for bill_type, data in _LAND_BILLS.items()
]

LAND_BILL_REPEAL_SPONSOR_POP_REQUIRED = {
    bill_type: data["repeal_sponsor_popularity_required"]
    for bill_type, data in _LAND_BILLS.items()
    if data["recurring"]
}


def land_bill_proposal_available(game_state) -> bool:
    senators_in_rome = [
        s for s in game_state.senators if s.faction and s.alive and s.location == "Rome"
    ]
    if len(senators_in_rome) < 2:
        return False
    game: Game = game_state.game
    for bill_type, effect, max_count in LAND_BILL_TYPES:
        already_proposed = has_unavailable_proposal(
            game, Measure.Type.PASS_LAND_BILL, {"bill_type": bill_type}
        )
        at_cap = game.count_effect(effect) >= max_count
        if not already_proposed and not at_cap:
            return True
    return False


def land_bill_repeal_proposal_available(game_state) -> bool:
    game: Game = game_state.game
    if has_unavailable_proposal(
        game, Measure.Type.REPEAL_LAND_BILL, {"bill_type": "II"}
    ) or has_unavailable_proposal(
        game, Measure.Type.REPEAL_LAND_BILL, {"bill_type": "III"}
    ):
        return False
    repealable_types = [
        bill_type
        for bill_type, effect, _ in LAND_BILL_TYPES
        if bill_type != "I" and game.count_effect(effect) > 0
    ]
    if not repealable_types:
        return False
    senators_in_rome = [
        s for s in game_state.senators if s.faction and s.alive and s.location == "Rome"
    ]
    for senator in senators_in_rome:
        for bill_type in repealable_types:
            if senator.popularity >= LAND_BILL_REPEAL_SPONSOR_POP_REQUIRED[bill_type]:
                return True
    return False


REJECT_RHODIAN_ALLIANCE_PROPOSAL = "Reject the Rhodian alliance"


def rhodian_alliance_rejection_proposal_available(game_state) -> bool:
    game: Game = game_state.game
    return game.rhodian_alliance_rejectable and not has_defeated_proposal(
        game, REJECT_RHODIAN_ALLIANCE_PROPOSAL
    )
