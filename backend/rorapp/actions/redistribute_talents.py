from typing import Any, Dict, Optional, List
from rorapp.actions.meta.base import ActionBase, ExecutionResult
from rorapp.classes.faction_status_item import FactionStatusItem
from rorapp.classes.random_resolver import RandomResolver
from rorapp.game_state.game_state_snapshot import GameStateSnapshot
from rorapp.helpers.hot.faction_senators import get_faction_senators
from rorapp.models import AvailableAction, Faction, Game, Senator


class RedistributeTalentsAction(ActionBase):
    NAME = "Redistribute talents"
    POSITION = 0

    @classmethod
    def is_allowed(
        cls, game_state: GameStateSnapshot, faction_id: int
    ) -> Optional[Faction]:

        faction = game_state.get_faction(faction_id)
        if (
            faction
            and not faction.has_status_item(FactionStatusItem.DONE)
            and game_state.game.phase == Game.Phase.REVENUE
            and game_state.game.sub_phase == Game.SubPhase.REDISTRIBUTION
        ):
            total_talents = (
                sum(
                    s.talents
                    for s in get_faction_senators(game_state.senators, faction.id)
                    if not s.rebel
                    and not s.captive
                )
                + faction.treasury
            )
            if total_talents > 0:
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

        allocation = selection.get("Allocation")
        if not isinstance(allocation, dict):
            return ExecutionResult(False)

        faction = Faction.objects.get(game=game_id, id=faction_id)
        # Captives may not give or receive money at all, and rebels may not move
        # money to or from the faction treasury (1.06.3)
        own_senators = list(
            Senator.objects.filter(
                game=game_id,
                faction=faction_id,
                alive=True,
                rebel=False,
                captor__isnull=True,
            )
        )

        valid_ids = {f"senator:{s.id}" for s in own_senators} | {"faction_treasury"}
        original_total = sum(s.talents for s in own_senators) + faction.treasury

        # Validate keys
        if set(allocation.keys()) - valid_ids:
            return ExecutionResult(False)

        # Validate all values are non-negative integers
        try:
            values = {k: int(v) for k, v in allocation.items()}
        except (ValueError, TypeError):
            return ExecutionResult(False)

        if any(v < 0 for v in values.values()):
            return ExecutionResult(False)

        # Validate total matches
        if sum(values.values()) != original_total:
            return ExecutionResult(False)

        # Apply changes
        for senator in own_senators:
            key = f"senator:{senator.id}"
            senator.talents = values.get(key, 0)
            senator.save()

        faction.treasury = values.get("faction_treasury", faction.treasury)
        faction.save()

        return ExecutionResult(True)
