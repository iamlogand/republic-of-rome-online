from typing import Any, Dict, List, Optional

from rorapp.helpers.hot.consul_for_life import (
    consul_for_life_vote_bonus,
    consul_for_life_vote_bonus_message,
)
from rorapp.helpers.hot.game_data import load_land_bills
from rorapp.helpers.hot.text import format_list, pluralize
from rorapp.models import Faction, Log, Measure, Motion, Senator

_LAND_BILLS = load_land_bills()

_LAND_BILL_VOTE_CONFIG = {
    "yea": {
        "measure_type": Measure.Type.REPEAL_LAND_BILL,
        "pop_key": "repeal_voting_for_popularity_loss",
        "status_item": Senator.StatusItem.VOTED_YEA,
        "motion_method": "faction_vote_yea",
        "log_reason": "voting to repeal the land bill",
    },
    "nay": {
        "measure_type": Measure.Type.PASS_LAND_BILL,
        "pop_key": "pass_against_popularity",
        "status_item": Senator.StatusItem.VOTED_NAY,
        "motion_method": "faction_vote_nay",
        "log_reason": "voting against the land bill",
    },
}


def faction_senators_attending_senate(game_id: int, faction: Faction) -> List[Senator]:
    # Only senators in Rome attend the meeting and control votes (1.09.11, 1.09.13)
    return list(
        Senator.objects.filter(
            game_id=game_id, faction=faction, alive=True, location="Rome"
        )
    )


def record_faction_vote(
    game_id: int,
    faction: Faction,
    direction: str,
    motion: Optional[Motion],
    senators: List[Senator],
) -> None:
    """Record a whole-faction yea or nay vote.

    *direction* must be ``"yea"`` or ``"nay"``.
    """
    config: Dict[str, Any] = _LAND_BILL_VOTE_CONFIG[direction]

    # Check for land bill popularity effects
    land_bill_pop = None
    if motion:
        measure = motion.measures.filter(type=config["measure_type"]).first()
        if measure:
            bill_type = str(measure.parameters.get("bill_type", ""))
            if bill_type:
                land_bill_pop = _LAND_BILLS[bill_type][config["pop_key"]]

    is_consul_for_life_vote = (
        motion is not None
        and motion.measures.filter(
            type=Measure.Type.NOMINATE_CONSUL_FOR_LIFE
        ).exists()
    )

    vote_count = 0
    for senator in senators:
        senator.add_status_item(config["status_item"])
        vote_count += senator.votes + consul_for_life_vote_bonus(
            senator, is_consul_for_life_vote
        )
        if land_bill_pop is not None:
            senator.change_popularity(land_bill_pop)

    update_fields = ["status_items"]
    if land_bill_pop is not None:
        update_fields.append("popularity")
    Senator.objects.bulk_update(senators, update_fields)

    if motion:
        senator_vote_counts = {
            s.id: s.votes
            + consul_for_life_vote_bonus(s, is_consul_for_life_vote)
            for s in senators
        }
        getattr(motion, config["motion_method"])(
            faction.id, senator_vote_counts
        )
        motion.save(update_fields=["senator_votes", "faction_voting_states"])

    log_message = (
        f"Senators in {faction.display_name} voted {direction} with "
        f"{pluralize(vote_count, 'vote')}."
    )
    bonus_message = consul_for_life_vote_bonus_message(
        senators, is_consul_for_life_vote
    )
    if bonus_message:
        log_message += f" {bonus_message}"
    Log.create_object(game_id, log_message)

    if land_bill_pop is not None:
        names = format_list([s.display_name for s in senators])
        Log.create_object(
            game_id,
            f"{names} of {faction.display_name} lost {abs(land_bill_pop)} popularity for {config['log_reason']}.",
        )
