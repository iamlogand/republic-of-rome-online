from typing import TYPE_CHECKING

from rorapp.classes.faction_status_item import FactionStatusItem
from rorapp.helpers.cold.active_motion import get_voting_motion
from rorapp.helpers.hot.consul_for_life import consul_for_life_vote_bonus
from rorapp.models.measure import Measure
from rorapp.models.war import War

if TYPE_CHECKING:
    from rorapp.models.game import Game


def count_unprosecuted_wars(game: "Game") -> int:
    return game.wars.filter(unprosecuted=True).count()


def get_votes_pending(game: "Game") -> int:
    motion = get_voting_motion(game)
    is_consul_for_life_vote = (
        motion is not None
        and motion.measures.filter(
            type=Measure.Type.NOMINATE_CONSUL_FOR_LIFE
        ).exists()
    )
    votes = 0
    for faction in game.factions.all():
        if not faction.has_status_item(FactionStatusItem.DONE):
            for senator in faction.senators.filter(alive=True, location="Rome"):
                votes += senator.votes + consul_for_life_vote_bonus(
                    senator, is_consul_for_life_vote
                )
    return votes
