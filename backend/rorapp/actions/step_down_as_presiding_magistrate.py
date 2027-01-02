from typing import Any, Dict, List, Optional
from rorapp.actions.meta.base import ActionBase, ExecutionResult
from rorapp.classes.random_resolver import RandomResolver
from rorapp.game_state.game_state_snapshot import GameStateSnapshot
from rorapp.actions.helpers.cold.unanimous_defeat import step_down_by_choice
from rorapp.helpers.hot.faction_senators import get_faction_senators
from rorapp.models import AvailableAction, Faction, Senator


class StepDownAsPresidingMagistrateAction(ActionBase):
    NAME = "Step down as Presiding Magistrate"
    POSITION = 0

    @classmethod
    def is_allowed(
        cls, game_state: GameStateSnapshot, faction_id: int
    ) -> Optional[Faction]:

        faction = game_state.get_faction(faction_id)
        if not faction:
            return None

        presiding_magistrate = next(
            (s for s in get_faction_senators(game_state.senators, faction.id)
             if s.has_status_item(Senator.StatusItem.UNANIMOUSLY_DEFEATED)),
            None,
        )
        return faction if presiding_magistrate else None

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

        presiding_magistrate = next(
            (
                s
                for s in Senator.objects.filter(game=game_id, faction_id=faction_id)
                if s.has_status_item(Senator.StatusItem.UNANIMOUSLY_DEFEATED)
            ),
            None,
        )
        if not presiding_magistrate:
            return ExecutionResult(False, "No unanimous defeat pending.")

        step_down_by_choice(game_id, presiding_magistrate.id)
        return ExecutionResult(True)
