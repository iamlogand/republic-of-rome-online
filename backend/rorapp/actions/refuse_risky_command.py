from typing import Any, Dict, Optional, List
from rorapp.actions.meta.base import ActionBase, ExecutionResult
from rorapp.classes.random_resolver import RandomResolver
from rorapp.game_state.game_state_snapshot import GameStateSnapshot
from rorapp.helpers.hot.active_motion import get_voting_motion, motion_has_any_measure_type
from rorapp.helpers.hot.faction_senators import get_faction_senators
from rorapp.helpers.cold.clear_proposal_state import clear_proposal_state
from rorapp.models import AvailableAction, Faction, Game, Measure, Senator, Log


class RefuseRiskyCommandAction(ActionBase):
    NAME = "Refuse risky command"
    POSITION = 0

    @classmethod
    def is_allowed(
        cls, game_state: GameStateSnapshot, faction_id: int
    ) -> Optional[Faction]:

        if game_state.game.sub_phase == Game.SubPhase.PROSECUTION:
            return None

        motion = get_voting_motion(game_state.motions)
        if motion and motion_has_any_measure_type(
            motion, [Measure.Type.PASS_LAND_BILL, Measure.Type.ELECT_GOVERNOR]
        ):
            return None

        faction = game_state.get_faction(faction_id)
        if faction and any(
            s for s in get_faction_senators(game_state.senators, faction.id)
            if s.has_status_item(Senator.StatusItem.CONSENT_REQUIRED)
        ):
            return faction
        return None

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

        game = Game.objects.get(id=game_id)
        faction = Faction.objects.get(game=game_id, id=faction_id)
        if not faction:
            return ExecutionResult(False)

        for senator in faction.senators.all():
            if senator.has_status_item(Senator.StatusItem.CONSENT_REQUIRED):
                senator.remove_status_item(Senator.StatusItem.CONSENT_REQUIRED)
                senator.save()
                Log.create_object(
                    game_id,
                    f"{senator.display_name} refused the risky command.",
                )

        game.save()
        clear_proposal_state(game_id)

        return ExecutionResult(True)
