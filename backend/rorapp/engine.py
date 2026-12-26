from typing import Any, Dict, Optional, Set

from django.db.models import F

from rorapp.actions.meta.execution_result import ExecutionResult
from rorapp.actions.meta.registry import action_registry
from rorapp.classes.random_resolver import RandomResolver, RealRandomResolver
from rorapp.effects.meta.registry import effect_registry
from rorapp.game_state.game_state_snapshot import GameStateSnapshot
from rorapp.helpers.active_motion import has_active_proposal
from rorapp.measures.meta.manager import execute_motion, run_pipeline, submit_motion_for_voting
from rorapp.models import AvailableAction, Faction, Game, Motion
from rorapp.models.pending_decision import PendingDecision
from rorapp.pending_decisions.meta.manager import compute_pending_decisions

MAX_EFFECT_CASCADE_ITERATIONS = 500


class GameEngine:
    """Sole orchestrator for the four game systems.

    Systems (effects, actions, pending_decisions, measures) must NOT
    import from each other. Only this class knows how they compose.
    """

    @staticmethod
    def tick(game_id: int, random_resolver: Optional[RandomResolver] = None) -> None:
        """Full game tick: cascade effects, then recompute player-facing state."""
        random_resolver = random_resolver or RealRandomResolver()
        GameEngine._run_effect_cascade(game_id, random_resolver)
        GameEngine._recompute_state(game_id)

    @staticmethod
    def run_measure_pipeline(motion: Motion) -> None:
        """Recompute measure options for a BUILDING motion.
        Entry point for the WebSocket consumer."""
        run_pipeline(motion)

    @staticmethod
    def recompute_state(game_id: int) -> None:
        """Recompute actions + pending decisions + step.
        Entry point for the WebSocket consumer after the pipeline runs."""
        GameEngine._recompute_state(game_id)

    @staticmethod
    def submit_action(
        game_id: int,
        faction_id: int,
        action_base_name: str,
        selection: Dict[str, Any],
        random_resolver: RandomResolver,
    ) -> ExecutionResult:
        """Single entry point for executing a player action.

        Looks up the action class, checks is_allowed, handles motion
        pre-submission (via MOTION_SUBMIT_FILTER), delegates to the
        action's execute(), and runs a tick on success.
        """
        snapshot = GameStateSnapshot(game_id)
        action_cls = None
        for cls in action_registry:
            if cls.NAME == action_base_name:
                if cls.is_allowed(snapshot, faction_id):
                    action_cls = cls
                    break
        if action_cls is None:
            return ExecutionResult(False, "Action not allowed")

        # Auto-submit a BUILDING motion if the action declares a filter
        # and no proposal is currently active
        if action_cls.MOTION_SUBMIT_FILTER is not None:
            game = Game.objects.get(id=game_id)
            if not has_active_proposal(game):
                motion = Motion.objects.filter(
                    game=game,
                    status=Motion.Status.BUILDING,
                    owner_id=faction_id,
                    **action_cls.MOTION_SUBMIT_FILTER,
                ).first()
                if not motion:
                    return ExecutionResult(False, "No proposal on the floor")
                faction = Faction.objects.get(game=game_id, id=faction_id)
                success, error = submit_motion_for_voting(game_id, motion, faction)
                if not success:
                    return ExecutionResult(False, error)

        result = action_cls.execute(game_id, faction_id, selection, random_resolver)
        if result.success:
            GameEngine.tick(game_id, random_resolver)
        return result

    # -- Private ------------------------------------------------------------

    @staticmethod
    def _run_effect_cascade(
        game_id: int, random_resolver: RandomResolver
    ) -> None:
        for iteration in range(MAX_EFFECT_CASCADE_ITERATIONS):
            snapshot = GameStateSnapshot(game_id)
            if snapshot.game.finished_on is not None:
                return

            building_before = GameEngine._get_motion_ids(
                game_id, Motion.Status.BUILDING
            )
            passed_before = GameEngine._get_motion_ids(
                game_id, Motion.Status.PASSED
            )

            executed = False
            for effect_cls in effect_registry:
                if effect_cls.validate(snapshot):
                    result = effect_cls.execute(game_id, random_resolver)
                    if not result:
                        raise RuntimeError(
                            f"{effect_cls.__name__}.execute() returned False "
                            f"but validate() returned True — this would cause "
                            f"an infinite cascade loop"
                        )
                    executed = True
                    break

            if not executed:
                return

            # Measure operations triggered by the effect that just ran
            GameEngine._handle_new_building_motions(game_id, building_before)
            GameEngine._handle_new_passed_motions(game_id, passed_before)

        raise RuntimeError(
            f"Effect cascade exceeded {MAX_EFFECT_CASCADE_ITERATIONS} iterations "
            f"for game {game_id} — likely an infinite loop"
        )

    @staticmethod
    def _handle_new_building_motions(
        game_id: int, before_ids: Set[int]
    ) -> None:
        after_ids = GameEngine._get_motion_ids(game_id, Motion.Status.BUILDING)
        for motion_id in after_ids - before_ids:
            motion = Motion.objects.get(id=motion_id)
            run_pipeline(motion)

    @staticmethod
    def _handle_new_passed_motions(
        game_id: int, before_ids: Set[int]
    ) -> None:
        after_ids = GameEngine._get_motion_ids(game_id, Motion.Status.PASSED)
        for motion_id in after_ids - before_ids:
            motion = Motion.objects.get(id=motion_id)
            execute_motion(motion)

    @staticmethod
    def _get_motion_ids(game_id: int, status: str) -> Set[int]:
        return set(
            Motion.objects.filter(game_id=game_id, status=status).values_list(
                "id", flat=True
            )
        )

    @staticmethod
    def _recompute_state(game_id: int) -> None:
        snapshot = GameStateSnapshot(game_id)

        # Actions
        available_actions = []
        if snapshot.game.finished_on is None:
            for action_cls in action_registry:
                for faction in snapshot.factions:
                    allowed_faction = action_cls.is_allowed(snapshot, faction.id)
                    if allowed_faction:
                        available_actions.extend(
                            action_cls.get_schema(snapshot, allowed_faction)
                        )

        AvailableAction.objects.filter(game=snapshot.game).delete()
        if available_actions:
            AvailableAction.objects.bulk_create(available_actions)

        # Pending decisions
        PendingDecision.objects.filter(game=snapshot.game).delete()
        if snapshot.game.finished_on is None:
            pending_decisions = compute_pending_decisions(snapshot)
            if pending_decisions:
                PendingDecision.objects.bulk_create(pending_decisions.values())

        # Step (atomic increment to avoid lost updates under concurrency)
        Game.objects.filter(id=game_id).update(step=F('step') + 1)
