from rorapp.helpers.cold.active_motion import compute_motion_description, get_voting_motion
from rorapp.models import Game, Log


def log_motion_result(game: Game, passed: bool) -> None:
    """Log the outcome of a motion, including the vote counts that decided it."""

    motion = get_voting_motion(game)
    if not motion:
        return

    description = compute_motion_description(motion)
    votes_yea = motion.votes_yea
    votes_nay = motion.votes_nay
    outcome = "passed" if passed else "defeated"
    Log.create_object(
        game.id,
        f"Motion {outcome}: {description}"
        f" ({votes_yea} yea, {votes_nay} nay).",
    )
