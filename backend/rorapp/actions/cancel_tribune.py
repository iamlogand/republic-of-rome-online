from typing import Any, Dict, List, Optional
from rorapp.actions.meta.base import ActionBase
from rorapp.actions.meta.execution_result import ExecutionResult
from rorapp.classes.faction_status_item import FactionStatusItem
from rorapp.classes.random_resolver import RandomResolver
from rorapp.game_state.game_state_live import GameStateLive
from rorapp.game_state.game_state_snapshot import GameStateSnapshot
from rorapp.helpers.active_motion import has_active_proposal
from rorapp.models import AvailableAction, Faction, Log


class CancelTribuneAction(ActionBase):
    NAME = "Cancel tribune"
    POSITION = 101

    @classmethod
    def is_allowed(
        cls, game_state: GameStateLive | GameStateSnapshot, faction_id: int
    ) -> Optional[Faction]:

        faction = game_state.get_faction(faction_id)
        if not faction:
            return None

        if not faction.has_status_item(FactionStatusItem.PLAYED_TRIBUNE):
            return None

        if has_active_proposal(game_state.game):
            return None

        return faction

    @classmethod
    def get_schema(
        cls, snapshot: GameStateSnapshot, faction_id: int
    ) -> List[AvailableAction]:

        faction = cls.is_allowed(snapshot, faction_id)
        if not faction:
            return []

        return [
            AvailableAction.objects.create(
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
        selection: Dict[str, Any],
        random_resolver: RandomResolver,
    ) -> ExecutionResult:

        faction = Faction.objects.get(game=game_id, id=faction_id)

        if not faction.has_status_item(FactionStatusItem.PLAYED_TRIBUNE):
            return ExecutionResult(False, "No tribune has been played.")

        faction.remove_status_item(FactionStatusItem.PLAYED_TRIBUNE)
        faction.save()

        Log.create_object(game_id, f"{faction.display_name} cancelled their tribune.")

        return ExecutionResult(True)
