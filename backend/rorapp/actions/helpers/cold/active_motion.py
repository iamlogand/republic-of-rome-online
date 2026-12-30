from __future__ import annotations

from typing import TYPE_CHECKING

from rorapp.models import Motion
from rorapp.models.game import Game

if TYPE_CHECKING:
    from rorapp.game_state.game_state_snapshot import GameStateSnapshot


def has_pm_submittable_motion(
    game_state: GameStateSnapshot, faction_id: int
) -> bool:
    """Check whether the PM faction has a BUILDING motion ready to submit.

    Used by voting actions to determine availability when no current_proposal
    is set yet — the first voting action by the PM auto-submits the motion.
    """
    motion = Motion.objects.filter(
        game=game_state.game,
        status=Motion.Status.BUILDING,
        owner_id=faction_id,
        proposed_via_tribune=False,
    ).first()
    if not motion:
        return False
    measures = list(motion.measures.order_by("position"))
    return bool(measures) and not any(m.validation_errors for m in measures)
