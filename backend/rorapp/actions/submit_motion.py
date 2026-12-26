from typing import Any, Dict, List, Optional

from rorapp.actions.meta.base import ActionBase, ExecutionResult
from rorapp.classes.random_resolver import RandomResolver
from rorapp.game_state.game_state_snapshot import GameStateSnapshot
from rorapp.helpers.hot.active_motion import _get_measures, has_active_proposal
from rorapp.models import AvailableAction, Faction, Game, Motion


class SubmitMotionAction(ActionBase):
    NAME = "Submit motion"
    POSITION = 0
    MOTION_SUBMIT_FILTER = {"proposed_via_tribune": True}

    @classmethod
    def _get_building_tribune_motion(
        cls, game_state: GameStateSnapshot, faction_id: int
    ) -> Optional[Motion]:
        motion = next(
            (
                m
                for m in game_state.motions
                if m.status == Motion.Status.BUILDING
                and m.owner_id == faction_id
                and m.proposed_via_tribune
            ),
            None,
        )
        if not motion:
            return None

        measures = _get_measures(motion)
        if not measures:
            return None

        if any(m.validation_errors for m in measures):
            return None

        return motion

    @classmethod
    def is_allowed(
        cls, game_state: GameStateSnapshot, faction_id: int
    ) -> Optional[Faction]:
        faction = game_state.get_faction(faction_id)
        if not faction:
            return None

        if game_state.game.phase != Game.Phase.SENATE:
            return None

        if game_state.game.sub_phase in (
            Game.SubPhase.START,
            Game.SubPhase.END,
            Game.SubPhase.ASSASSINATION_RESOLUTION,
        ):
            return None

        if has_active_proposal(game_state.motions):
            return None

        if not cls._get_building_tribune_motion(game_state, faction_id):
            return None

        return faction

    @classmethod
    def get_schema(
        cls, snapshot: GameStateSnapshot, faction: Faction
    ) -> List[AvailableAction]:
        return [
            AvailableAction(
                game=snapshot.game,
                faction=faction,
                base_name=cls.NAME,
                position=cls.POSITION,
                field_descriptors=[],
            )
        ]


    @classmethod
    def execute(
        cls,
        game_id: int,
        faction_id: int,
        snapshot: GameStateSnapshot,
        selection: Dict[str, Any],
        random_resolver: RandomResolver,
    ) -> ExecutionResult:
        # The engine handles motion submission via MOTION_SUBMIT_FILTER
        return ExecutionResult(True)
