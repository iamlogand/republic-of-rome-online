from typing import TYPE_CHECKING

from rorapp.helpers.cold.active_motion import get_voting_motion
from rorapp.helpers.hot.consul_for_life import consul_for_life_vote_bonus
from rorapp.models.measure import Measure

if TYPE_CHECKING:
    from rorapp.models.game import Game


def count_unprosecuted_wars(game: "Game") -> int:
    return game.wars.filter(unprosecuted=True).count()


def get_votes_pending(game: "Game") -> int:
    motion = get_voting_motion(game)
    if motion is None:
        return 0
    is_consul_for_life_vote = motion.measures.filter(
        type=Measure.Type.NOMINATE_CONSUL_FOR_LIFE
    ).exists()
    votes = 0
    for faction in game.factions.all():
        if not motion.is_faction_done_voting(faction.id):
            for senator in faction.senators.filter(alive=True, location="Rome"):
                votes += senator.votes + consul_for_life_vote_bonus(
                    senator, is_consul_for_life_vote, motion
                )
    return votes
