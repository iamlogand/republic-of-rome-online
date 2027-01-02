from typing import Any, Dict, List, Optional
from rorapp.actions.meta.base import ActionBase, ExecutionResult
from rorapp.classes.random_resolver import RandomResolver
from rorapp.game_state.game_state_snapshot import GameStateSnapshot
from rorapp.helpers.hot.faction_senators import get_faction_senators
from rorapp.models import AvailableAction, Faction, Log, Senator


class Lose1Influence(ActionBase):
    NAME = "Lose 1 Influence"
    POSITION = 0

    @classmethod
    def is_allowed(
        cls, game_state: GameStateSnapshot, faction_id: int
    ) -> Optional[Faction]:

        faction = game_state.get_faction(faction_id)
        if not faction:
            return None

        pm_senator = next(
            (s for s in get_faction_senators(game_state.senators, faction.id)
             if s.has_status_item(Senator.StatusItem.UNANIMOUSLY_DEFEATED)),
            None,
        )
        if pm_senator and pm_senator.influence > 0:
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

        pm_senator = next(
            (
                s
                for s in Senator.objects.filter(game=game_id, faction_id=faction_id)
                if s.has_status_item(Senator.StatusItem.UNANIMOUSLY_DEFEATED)
            ),
            None,
        )
        if not pm_senator:
            return ExecutionResult(False, "No unanimous defeat pending.")
        if pm_senator.influence == 0:
            return ExecutionResult(False, "Senator has no Influence to lose.")

        pm_senator.influence -= 1
        pm_senator.remove_status_item(Senator.StatusItem.UNANIMOUSLY_DEFEATED)
        pm_senator.save()

        Log.create_object(
            game_id,
            f"{pm_senator.display_name} decided to lose 1 Influence.",
        )

        return ExecutionResult(True)
