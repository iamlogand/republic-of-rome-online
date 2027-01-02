from typing import Iterable, List, Optional

from rorapp.helpers.hot.text import pluralize
from rorapp.models import Senator
from rorapp.models.motion import Motion

CONSUL_FOR_LIFE_PREFIX = "Elect Consul for Life "

ELECTION_INFLUENCE_REQUIRED = 21
APPOINTMENT_INFLUENCE_REQUIRED = 35


def is_eligible(senator: Senator) -> bool:
    return bool(senator.alive and senator.location == "Rome" and senator.faction)


def get_eligible_consul_for_life_candidates(senators) -> List[Senator]:
    return [
        s
        for s in senators
        if is_eligible(s) and s.influence >= ELECTION_INFLUENCE_REQUIRED
    ]


def get_consul_for_life(senators) -> Optional[Senator]:
    return next(
        (
            s
            for s in senators
            if s.alive and s.has_title(Senator.Title.CONSUL_FOR_LIFE)
        ),
        None,
    )


# The nominee adds his influence to his own vote total (1.09.821)
def consul_for_life_vote_bonus(
    senator: Senator, is_consul_for_life_vote: bool, motion: Optional[Motion] = None
) -> int:
    if (
        is_consul_for_life_vote
        and motion is not None
        and motion.has_senator_role(senator.id, Motion.SenatorRole.NAMED_IN_PROPOSAL)
    ):
        return senator.influence
    return 0


def consul_for_life_vote_bonus_message(
    voting_senators: Iterable[Senator],
    is_consul_for_life_vote: bool,
    motion: Optional[Motion] = None,
) -> str:
    """Describe the influence the nominee added to his own vote total (1.09.821).

    Only pass senators whose votes were actually counted, since an abstaining
    nominee contributes nothing.
    """

    for senator in voting_senators:
        bonus = consul_for_life_vote_bonus(senator, is_consul_for_life_vote, motion)
        if bonus > 0:
            return (
                f"{senator.display_name} added {pluralize(bonus, 'Vote')} to his "
                f"own total from his Influence as the Consul for Life nominee."
            )
    return ""
