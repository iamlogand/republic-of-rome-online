from typing import List, Optional, Tuple

from rorapp.models import Game, Measure, Motion, Senator


def get_assassination_participants(
    senators: List[Senator],
) -> Tuple[Optional[Senator], Optional[Senator]]:
    """Find the assassin and target from the given senator list by status items."""
    assassin = next(
        (s for s in senators if s.has_status_item(Senator.StatusItem.ASSASSIN)),
        None,
    )
    target = next(
        (
            s
            for s in senators
            if s.has_status_item(Senator.StatusItem.ASSASSINATION_TARGET)
        ),
        None,
    )
    return assassin, target


def is_land_bill_assassination(game: Game, target: Senator) -> bool:
    """
    True for an attempt on a sponsor of a land bill whose sponsors share a
    faction, the only attempt on which a caught assassin brings no consequences
    on his faction (1.09.623). A land bill suspended for a special major
    prosecution (1.09.74) is still the business before the senate, so check
    both VOTING and SUSPENDED motions.
    """

    # Check VOTING or SUSPENDED motions for land bill measures
    land_bill_motion = None
    for motion in Motion.objects.filter(
        game=game,
        status__in=[Motion.Status.VOTING, Motion.Status.SUSPENDED],
    ).prefetch_related("measures"):
        has_land_bill = motion.measures.filter(
            type__in=[Measure.Type.PASS_LAND_BILL, Measure.Type.REPEAL_LAND_BILL]
        ).exists()
        if has_land_bill:
            land_bill_motion = motion
            break

    if land_bill_motion is None:
        return False

    sponsor_ids = {
        int(senator_id)
        for senator_id, roles in land_bill_motion.senator_roles.items()
        if Motion.SenatorRole.NAMED_IN_PROPOSAL.value in roles
    }

    if target.id not in sponsor_ids:
        return False

    sponsors = list(Senator.objects.filter(game=game, alive=True, id__in=sponsor_ids))
    if len(sponsors) < 2:
        return False
    return all(s.faction_id == sponsors[0].faction_id for s in sponsors[1:])
