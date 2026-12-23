from typing import Any, Dict, List, Optional

from django.conf import settings

from rorapp.actions.meta.base import ActionBase
from rorapp.actions.meta.execution_result import ExecutionResult
from rorapp.classes.faction_status_item import FactionStatusItem
from rorapp.classes.random_resolver import RandomResolver
from rorapp.game_state.game_state_live import GameStateLive
from rorapp.game_state.game_state_snapshot import GameStateSnapshot
from rorapp.helpers.declare_revolt import declare_revolt
from rorapp.helpers.revolt import declaring_campaign, revolt_available
from rorapp.models import AvailableAction, Faction


class DeclareRevoltAction(ActionBase):
    NAME = "Declare revolt"
    POSITION = 0

    @classmethod
    def is_allowed(
        cls, game_state: GameStateLive | GameStateSnapshot, faction_id: int
    ) -> Optional[Faction]:
        if not settings.FEATURE_FLAGS.get("civil_war"):
            return None
        campaign = declaring_campaign(game_state, faction_id)
        if not campaign or not revolt_available(game_state, campaign):
            return None
        return game_state.get_faction(faction_id)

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
        campaign = declaring_campaign(GameStateLive(game_id), faction_id)
        if not campaign:
            return ExecutionResult(False, "It is not your commander's decision.")

        declare_revolt(campaign)

        faction = Faction.objects.get(game=game_id, id=faction_id)
        faction.remove_status_item(FactionStatusItem.AWAITING_DECISION)
        faction.save()
        return ExecutionResult(True)
