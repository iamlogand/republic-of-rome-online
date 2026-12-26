from typing import Any, Dict, List, Optional, Set, Tuple

from django.db.models import F

from rorapp.actions.meta.base import ExecutionResult
from rorapp.actions.meta.registry import action_registry
from rorapp.classes.random_resolver import RandomResolver, RealRandomResolver
from rorapp.effects.meta.registry import effect_registry
from rorapp.game_state.game_state_projection import GameStateProjection
from rorapp.game_state.game_state_snapshot import GameStateSnapshot
from rorapp.game_state.persist_projection import persist_projection
from rorapp.helpers.cold.active_motion import has_active_proposal
from rorapp.helpers.cold.senate_proposal import log_proposal
from rorapp.measures.meta.base import GroupType
import rorapp.measures.meta.measure_available_reasons as R
from rorapp.measures.meta.registry import measure_registry
from rorapp.models import AvailableAction, Faction, Game, Measure, Motion, Senator
from rorapp.models.pending_decision import PendingDecision
from rorapp.pending_decisions.meta.registry import pending_decision_registry

MAX_EFFECT_CASCADE_ITERATIONS = 500


def run_measure_pipeline(motion: Motion) -> None:
    """Recompute parameter_options for each measure and available_measure_types
    for the motion. Sanitizes parameters and persists everything."""

    snapshot = GameStateSnapshot(motion.game_id)
    projection = GameStateProjection(snapshot)
    measures = _enforce_group_compatibility(
        list(motion.measures.order_by("position"))
    )

    for measure in measures:
        measure_cls = measure_registry.get(measure.type)
        if not measure_cls:
            continue

        options = measure_cls.get_options(projection)
        sanitized = measure_cls.sanitize(options, measure.parameters)

        measure.parameter_options = options
        measure.parameters = sanitized

        errors = measure_cls.validate(projection, sanitized)
        measure.validation_errors = errors
        measure.save(
            update_fields=["parameter_options", "parameters", "validation_errors"]
        )

        if not errors:
            measure_cls.project(projection, sanitized)

    motion_group_type = _get_motion_group_type(measures)
    available_types = _get_available_measure_types(projection, motion_group_type, measures)
    motion.available_measure_types = available_types
    motion.save(update_fields=["available_measure_types"])


def execute_motion(motion: Motion) -> None:
    """Execute all measures of a passed motion in order."""
    measures = list(motion.measures.order_by("position"))

    snapshot = GameStateSnapshot(motion.game_id)
    projection = GameStateProjection(snapshot)

    for measure in measures:
        measure_cls = measure_registry.get(measure.type)
        if not measure_cls:
            continue
        measure_cls.project(projection, measure.parameters)

    Measure.objects.bulk_update(measures, ["parameters"])
    persist_projection(projection)


DEFEATED_STATUSES = [
    Motion.Status.REJECTED,
    Motion.Status.VETOED,
    Motion.Status.ACCUSED_FREED,
]


def _stable_json(params: dict) -> str:
    """Produce a deterministic JSON string for dict comparison."""
    import json
    return json.dumps(params, sort_keys=True)


def is_defeated_motion_duplicate(
    game: Game, measures: List[Measure]
) -> bool:
    """Check if the exact same combination of measures was previously defeated.

    Used by submit_motion_for_voting to prevent re-submitting a rejected
    proposal.  Compares canonical parameters using dict equality.
    """
    from collections import Counter

    def _canonicalize(measure_type: str, params: dict) -> Tuple[str, str]:
        measure_cls = measure_registry.get(measure_type)
        if measure_cls and hasattr(measure_cls, "canonical_params"):
            params = measure_cls.canonical_params(params)
        return (measure_type, _stable_json(params))

    current_sig = Counter(_canonicalize(m.type, m.parameters) for m in measures)

    defeated_motions = Motion.objects.filter(
        game=game, turn=game.turn, status__in=DEFEATED_STATUSES
    ).prefetch_related("measures")
    for motion in defeated_motions:
        defeated_sig = Counter(
            (m.type, _stable_json(m.canonical_parameters))
            for m in motion.measures.all()
        )
        if current_sig == defeated_sig:
            return True
    return False


def submit_motion_for_voting(
    game_id: int, motion: Motion, faction: Faction
) -> Tuple[bool, str]:
    """Transition a BUILDING motion to VOTING.

    Returns (success, error_message). On success error_message is empty.
    """

    game = Game.objects.get(id=game_id)
    measures = list(motion.measures.order_by("position"))

    if not measures:
        return False, "Motion has no measures"

    if any(m.validation_errors for m in measures):
        return False, "Motion has invalid measures"

    # Validate measure types and check if this exact motion was previously defeated
    for measure in measures:
        measure_cls = measure_registry.get(measure.type)
        if not measure_cls:
            return False, f"Unknown measure type: {measure.type}"

    if is_defeated_motion_duplicate(game, measures):
        return False, "This proposal was previously rejected"

    # Populate description and canonical_parameters on each measure
    for measure in measures:
        measure_cls = measure_registry.get(measure.type)
        if measure_cls:
            try:
                measure.description = measure_cls.get_description(
                    game_id, measure.parameters
                )
            except Exception:
                measure.description = ""
            if hasattr(measure_cls, "canonical_params"):
                measure.canonical_parameters = measure_cls.canonical_params(
                    measure.parameters
                )
            else:
                measure.canonical_parameters = measure.parameters
    Measure.objects.bulk_update(
        measures, ["description", "canonical_parameters"]
    )

    # Transition motion to voting
    motion.status = Motion.Status.VOTING
    motion.save(update_fields=["status"])

    # Mark named senators
    senators = list(Senator.objects.filter(game=game, alive=True))
    named_ids: set[int] = set()
    for measure in measures:
        measure_cls = measure_registry.get(measure.type)
        if measure_cls:
            named_ids.update(measure_cls.get_named_senator_ids(measure.parameters))
    for senator in senators:
        if senator.id in named_ids:
            senator.add_status_item(Senator.StatusItem.NAMED_IN_PROPOSAL)
    Senator.objects.bulk_update(
        [s for s in senators if s.id in named_ids], ["status_items"]
    )

    # Log the proposal
    log_proposal(game_id, faction, game)

    # Run measure-specific submission hooks (e.g. prosecution setup)
    for measure in measures:
        measure_cls = measure_registry.get(measure.type)
        if measure_cls:
            measure_cls.prepare_for_voting(game, motion, measure.parameters)

    return True, ""


def _enforce_group_compatibility(measures: List[Measure]) -> List[Measure]:
    """Remove measures that conflict with the last measure's group type.

    The last measure always wins: if it is standalone (NONE) only it survives;
    if it belongs to a named group, all measures sharing that group survive and
    the rest are deleted.
    """
    if not measures:
        return measures

    last_cls = measure_registry.get(measures[-1].type)
    if not last_cls:
        return measures

    last_group = last_cls.GROUP_TYPE

    to_keep: List[Measure] = []
    to_delete: List[Measure] = []

    for measure in measures:
        measure_cls = measure_registry.get(measure.type)
        if not measure_cls:
            to_delete.append(measure)
            continue

        if last_group == GroupType.NONE:
            # Standalone: only keep the last measure
            if measure is measures[-1]:
                to_keep.append(measure)
            else:
                to_delete.append(measure)
        else:
            # Named group: keep measures with the same group
            if measure_cls.GROUP_TYPE == last_group:
                to_keep.append(measure)
            else:
                to_delete.append(measure)

    if not to_delete:
        return measures

    for measure in to_delete:
        measure.delete()

    for i, measure in enumerate(to_keep):
        if measure.position != i:
            measure.position = i
            measure.save(update_fields=["position"])

    return to_keep


def _get_motion_group_type(measures: List[Measure]) -> Optional[GroupType]:
    """Derive the motion's effective group type from its existing measures."""
    if not measures:
        return None
    first_cls = measure_registry.get(measures[0].type)
    if not first_cls:
        return None
    return first_cls.GROUP_TYPE


def _get_available_measure_types(
    projection: GameStateProjection,
    motion_group_type: Optional[GroupType],
    measures: List[Measure],
) -> Dict[str, dict]:
    """Check which measure types can still be added, with reasons for unavailability."""
    existing_types = {m.type for m in measures}
    result = {}
    for measure_type, measure_cls in measure_registry.items():
        reasons: List[str] = []

        if motion_group_type is not None:
            if motion_group_type == GroupType.NONE:
                reasons.append(R.STANDALONE_MEASURE_EXISTS)
            elif measure_cls.GROUP_TYPE != motion_group_type:
                reasons.append(
                    R.incompatible_motion_type(motion_group_type.value)
                )

        if (
            not reasons
            and not measure_cls.ALLOW_MULTIPLE
            and measure_type in existing_types
        ):
            reasons.append(R.ALREADY_IN_MOTION)

        if not reasons:
            available, game_reasons = measure_cls.is_available(projection)
            reasons.extend(game_reasons)

        result[measure_type] = {
            "available": len(reasons) == 0,
            "reasons": reasons,
        }
    return result


def compute_pending_decisions(
    snapshot: GameStateSnapshot,
) -> Dict[int, PendingDecision]:
    results: Dict[int, Tuple[int, PendingDecision]] = {}

    for provider_cls in pending_decision_registry:
        for faction_id, description in provider_cls.get_decisions(snapshot):
            current = results.get(faction_id)
            if current is None or provider_cls.PRIORITY < current[0]:
                faction = snapshot.get_faction(faction_id)
                if faction:
                    results[faction_id] = (
                        provider_cls.PRIORITY,
                        PendingDecision(
                            game=snapshot.game,
                            faction=faction,
                            description=description,
                        ),
                    )

    return {fid: pd for fid, (_, pd) in results.items()}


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
        run_measure_pipeline(motion)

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
        result = GameEngine._prepare_and_execute(
            game_id, faction_id, action_base_name, selection, random_resolver
        )
        if result.success:
            GameEngine.tick(game_id, random_resolver)
        return result

    @staticmethod
    def execute_action(
        game_id: int,
        faction_id: int,
        action_base_name: str,
        selection: Dict[str, Any],
        random_resolver: RandomResolver,
    ) -> ExecutionResult:
        """Execute a player action without running a tick afterward.

        Same as submit_action but skips the post-success tick.
        Useful for testing intermediate state between execute and tick.
        """
        return GameEngine._prepare_and_execute(
            game_id, faction_id, action_base_name, selection, random_resolver
        )

    # -- Private ------------------------------------------------------------

    @staticmethod
    def _prepare_and_execute(
        game_id: int,
        faction_id: int,
        action_base_name: str,
        selection: Dict[str, Any],
        random_resolver: RandomResolver,
    ) -> ExecutionResult:
        """Shared core of submit_action / execute_action."""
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

        snapshot = GameStateSnapshot(game_id)
        return action_cls.execute(game_id, faction_id, snapshot, selection, random_resolver)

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
                    result = effect_cls.execute(game_id, snapshot, random_resolver)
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
            run_measure_pipeline(motion)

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
