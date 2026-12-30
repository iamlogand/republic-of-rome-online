from typing import TYPE_CHECKING, List, Optional

if TYPE_CHECKING:
    from rorapp.game_state.game_state_snapshot import GameStateSnapshot

from rorapp.helpers.hot.measure import measure_description
from rorapp.models.faction import Faction
from rorapp.models.fleet import Fleet
from rorapp.models.legion import Legion
from rorapp.models.measure import Measure
from rorapp.models.motion import Motion
from rorapp.models.senator import Senator


def has_active_proposal(motions: List[Motion]) -> bool:
    """True if any motion is currently being voted on."""
    return any(m.status == Motion.Status.VOTING for m in motions)


def get_voting_motion(motions: List[Motion]) -> Optional[Motion]:
    """Return the single VOTING motion, or None."""
    return next((m for m in motions if m.status == Motion.Status.VOTING), None)


def get_pending_motion(motions: List[Motion]) -> Optional[Motion]:
    """Return the oldest reservation regardless of snapshot ordering."""
    pending = [m for m in motions if m.status == Motion.Status.PENDING]
    return min(pending, key=lambda m: m.id) if pending else None


def unsubmitted_tribune_owner_ids(motions: List[Motion]) -> set[int]:
    """Include both the current draft and every queued reservation."""
    return {
        m.owner_id
        for m in motions
        if m.proposed_via_tribune
        and m.status in (Motion.Status.PENDING, Motion.Status.BUILDING)
    }


def get_building_motion(motions: List[Motion]) -> Optional[Motion]:
    """Return the single BUILDING motion, or None."""
    return next((m for m in motions if m.status == Motion.Status.BUILDING), None)


def get_suspended_motion(motions: List[Motion]) -> Optional[Motion]:
    """Return the single SUSPENDED motion, or None."""
    return next((m for m in motions if m.status == Motion.Status.SUSPENDED), None)


def get_interrupted_motion(motions: List[Motion]) -> Optional[Motion]:
    """Return the single motion whose vote a tribune interrupted, or None."""
    return next((m for m in motions if m.status == Motion.Status.INTERRUPTED), None)


def get_interruptible_motion(
    motions: List[Motion], senators: List[Senator], faction_id: int
) -> Optional[Motion]:
    """Return the motion whose vote the faction's tribune would suspend.

    Only a vote on sending the presiding magistrate to war can be suspended, by a
    faction yet to vote (1.09.642), and not if a tribune raised it (1.09.151).
    """
    motion = get_voting_motion(motions)
    if (
        motion
        and not motion.proposed_via_tribune
        and not motion.is_faction_done_voting(faction_id)
        and motion_has_any_measure_type(
            motion, [Measure.Type.DEPLOY_FORCES, Measure.Type.REPLACE_PROCONSUL]
        )
        and any(
            s.has_title(Senator.Title.PRESIDING_MAGISTRATE)
            and motion.has_senator_role(s.id, Motion.SenatorRole.NAMED_IN_PROPOSAL)
            for s in senators
        )
    ):
        return motion
    return None


def has_active_motion(motions: List[Motion]) -> bool:
    """True if any motion is BUILDING or VOTING."""
    return any(
        m.status in (Motion.Status.BUILDING, Motion.Status.VOTING) for m in motions
    )


def _get_measures(motion: Motion) -> List[Measure]:
    """Get prefetched measures from a motion, ordered by position."""
    return sorted(motion.measures.all(), key=lambda m: m.position)


def compute_motion_description(motion: Motion) -> str:
    """Join descriptions of all measures in the motion."""
    measures = _get_measures(motion)
    descriptions = [measure_description(m, motion.game_id) for m in measures]
    return "; ".join(d for d in descriptions if d)


def motion_has_measure_type(motion: Motion, measure_type: str) -> bool:
    """Check if a motion contains a measure of the given type."""
    return any(m.type == measure_type for m in motion.measures.all())


def motion_has_any_measure_type(motion: Motion, measure_types: list) -> bool:
    """Check if a motion contains a measure of any of the given types."""
    type_set = set(measure_types)
    return any(m.type in type_set for m in motion.measures.all())


_UNAVAILABLE_STATUSES = frozenset(
    {
        Motion.Status.PASSED,
        Motion.Status.REJECTED,
        Motion.Status.INVALIDATED,
    }
)

# The senate may propose each type of land bill once per turn, voted on or not (1.09.62)
_LAND_BILL_TYPES = frozenset(
    {Measure.Type.PASS_LAND_BILL, Measure.Type.REPEAL_LAND_BILL}
)


def has_unavailable_proposal(
    motions: List[Motion],
    turn: int,
    measure_type: str,
    params_match: Optional[dict] = None,
) -> bool:
    """Check if a motion with the given measure type and matching parameters
    has already been passed, rejected, or invalidated this turn. A veto only
    uses up a land bill."""
    for motion in motions:
        if motion.turn != turn:
            continue
        if motion.status not in _UNAVAILABLE_STATUSES and not (
            motion.status == Motion.Status.VETOED and measure_type in _LAND_BILL_TYPES
        ):
            continue
        for measure in motion.measures.all():
            if measure.type != measure_type:
                continue
            if params_match is None:
                return True
            if all(measure.parameters.get(k) == v for k, v in params_match.items()):
                return True
    return False


def has_pm_submittable_motion(snapshot: "GameStateSnapshot", faction_id: int) -> bool:
    """Check whether the PM faction has a BUILDING motion ready to submit.

    Used by voting actions to determine availability when no current_proposal
    is set yet — the first voting action by the PM auto-submits the motion.
    """
    motion = next(
        (
            m
            for m in snapshot.motions
            if m.status == Motion.Status.BUILDING
            and m.owner_id == faction_id
            and not m.proposed_via_tribune
        ),
        None,
    )
    if not motion:
        return False
    measures = _get_measures(motion)
    return (
        bool(measures)
        and not any(m.validation_errors for m in measures)
        and not any(snapshot.outstanding_consents(m) for m in measures)
    )


_DEFEATED_STATUSES = frozenset(
    {
        Motion.Status.REJECTED,
        Motion.Status.ACCUSED_FREED,
    }
)

# A veto cancels the vote rather than defeating the proposal, so only the slate of
# a vetoed election and the accused of a vetoed prosecution stay barred (1.09.152)
_BARRED_BY_VETO = frozenset(
    {
        Measure.Type.ELECT_CONSULS,
        Measure.Type.ELECT_CENSOR,
        Measure.Type.ELECT_DICTATOR,
        Measure.Type.ELECT_GOVERNOR,
        Measure.Type.MAJOR_PROSECUTION,
        Measure.Type.MINOR_PROSECUTION,
    }
)


def is_defeated_motion(motion: Motion) -> bool:
    return motion.status in _DEFEATED_STATUSES or (
        motion.status == Motion.Status.VETOED
        and any(m.type in _BARRED_BY_VETO for m in motion.measures.all())
    )


def get_defeated_measures(motions: List[Motion]) -> List[Measure]:
    """Return all Measure objects from defeated motions (in-memory)."""
    result: List[Measure] = []
    for motion in motions:
        if is_defeated_motion(motion):
            result.extend(motion.measures.all())
    return result


def is_consul_for_life_proposed(motions: List[Motion]) -> bool:
    """True if any motion this turn contains a NOMINATE_CONSUL_FOR_LIFE measure."""
    for motion in motions:
        for measure in motion.measures.all():
            if measure.type == Measure.Type.NOMINATE_CONSUL_FOR_LIFE:
                return True
    return False


def get_disbanded_numbers(
    motions: List[Motion],
    legions: List[Legion],
    fleets: List[Fleet],
    phase: Optional[str],
) -> tuple:
    """Return (legion_numbers, fleet_numbers) disbanded this turn (in-memory).

    Mirrors helpers/cold/active_motion.get_disbanded_numbers but scans
    prefetched motions and in-memory legion/fleet lists instead of querying.
    """
    from rorapp.models.game import Game

    if phase != Game.Phase.SENATE:
        return [], []
    legion_ids: List[int] = []
    fleet_ids: List[int] = []
    for motion in motions:
        if motion.status != Motion.Status.PASSED:
            continue
        for measure in motion.measures.all():
            if measure.type in (
                Measure.Type.DISBAND_FORCES,
                Measure.Type.REJECT_RHODIAN_ALLIANCE,
            ):
                legion_ids.extend(measure.parameters.get("legion_ids") or [])
                fleet_ids.extend(measure.parameters.get("fleet_ids") or [])
    legion_id_set = set(legion_ids)
    fleet_id_set = set(fleet_ids)
    legion_numbers = sorted(l.number for l in legions if l.id in legion_id_set)
    fleet_numbers = sorted(f.number for f in fleets if f.id in fleet_id_set)
    return legion_numbers, fleet_numbers


def faction_is_done_voting(motions: List[Motion], faction_id: int) -> bool:
    motion = get_voting_motion(motions)
    return motion is not None and motion.is_faction_done_voting(faction_id)


def all_factions_done_voting(motions: List[Motion], factions: List[Faction]) -> bool:
    motion = get_voting_motion(motions)
    if not motion:
        return False
    return all(motion.is_faction_done_voting(f.id) for f in factions)


def any_faction_called_to_vote(motions: List[Motion]) -> bool:
    motion = get_voting_motion(motions)
    return motion is not None and motion.any_faction_called_to_vote()


def faction_is_called_to_vote(motions: List[Motion], faction_id: int) -> bool:
    motion = get_voting_motion(motions)
    return motion is not None and motion.is_faction_called_to_vote(faction_id)


def get_senator_with_role(
    senators: List[Senator], motions: List[Motion], role: Motion.SenatorRole
) -> Optional[Senator]:
    motion = get_voting_motion(motions)
    if not motion:
        return None
    senator_id = motion.get_senator_id_with_role(role)
    if senator_id is None:
        return None
    return next((s for s in senators if s.id == senator_id), None)


def senator_has_role_in_voting_motion(
    motions: List[Motion], senator_id: int, role: Motion.SenatorRole
) -> bool:
    motion = get_voting_motion(motions)
    return motion is not None and motion.has_senator_role(senator_id, role)


def senator_is_named_in_active_motion(motions: List[Motion], senator_id: int) -> bool:
    """Check BUILDING or VOTING motions for NAMED_IN_PROPOSAL role."""
    for m in motions:
        if m.status in (Motion.Status.BUILDING, Motion.Status.VOTING):
            if m.has_senator_role(senator_id, Motion.SenatorRole.NAMED_IN_PROPOSAL):
                return True
    return False


def senator_voted_nay(motions: List[Motion], senator_id: int) -> bool:
    motion = get_voting_motion(motions)
    if not motion:
        return False
    vote = motion.senator_votes.get(str(senator_id), {})
    return vote.get("choice") == Motion.VoteChoice.NAY.value
