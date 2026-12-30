from typing import Optional

from django.db import transaction

from rorapp.actions.helpers.cold.tribune import transfer_draft
from rorapp.classes.random_resolver import RandomResolver, RealRandomResolver
from rorapp.effects.meta.registry import effect_registry
from rorapp.engine.measure_pipeline import execute_motion, run_measure_pipeline
from rorapp.engine.state_recomputation import recompute_state
from rorapp.game_state.game_state_snapshot import GameStateSnapshot
from rorapp.helpers.hot.presiding_magistrate import find_presiding_magistrate_faction
from rorapp.models import Motion

MAX_EFFECT_CASCADE_ITERATIONS = 500


@transaction.atomic
def tick(game_id: int, random_resolver: Optional[RandomResolver] = None) -> None:
    """Full game tick: cascade effects, then recompute player-facing state."""
    random_resolver = random_resolver or RealRandomResolver()
    _run_effect_cascade(game_id, random_resolver)
    _refresh_building_motions(game_id)
    recompute_state(game_id)


def _refresh_building_motions(game_id: int) -> None:
    pm = find_presiding_magistrate_faction(GameStateSnapshot(game_id))
    for motion in Motion.objects.filter(game_id=game_id, status=Motion.Status.BUILDING):
        if pm and not motion.proposed_via_tribune and motion.owner_id != pm.id:
            transfer_draft(motion, pm, via_tribune=False)
        else:
            run_measure_pipeline(motion)


def _run_effect_cascade(
    game_id: int, random_resolver: RandomResolver
) -> None:
    for iteration in range(MAX_EFFECT_CASCADE_ITERATIONS):
        snapshot = GameStateSnapshot(game_id)
        if snapshot.game.finished_on is not None:
            return

        result = None
        for effect_cls in effect_registry:
            if effect_cls.validate(snapshot):
                result = effect_cls.execute(game_id, snapshot, random_resolver)
                if not result.executed:
                    raise RuntimeError(
                        f"{effect_cls.__name__}.execute() returned "
                        f"executed=False but validate() returned True "
                        f"— this would cause an infinite cascade loop"
                    )
                break

        if result is None:
            return

        for motion_id in result.new_building_motion_ids:
            motion = Motion.objects.get(id=motion_id)
            run_measure_pipeline(motion)
        for motion_id in result.new_passed_motion_ids:
            motion = Motion.objects.get(id=motion_id)
            execute_motion(motion)

    raise RuntimeError(
        f"Effect cascade exceeded {MAX_EFFECT_CASCADE_ITERATIONS} iterations "
        f"for game {game_id} — likely an infinite loop"
    )
