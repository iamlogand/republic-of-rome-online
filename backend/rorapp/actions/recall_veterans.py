from typing import Any, Dict, List, Optional

from rorapp.actions.meta.action_base import ActionBase
from rorapp.actions.meta.execution_result import ExecutionResult
from rorapp.classes.random_resolver import RandomResolver
from rorapp.game_state.game_state_live import GameStateLive
from rorapp.game_state.game_state_snapshot import GameStateSnapshot
from rorapp.helpers.revolt_strength import update_revolt_strength
from rorapp.helpers.unit_lists import unit_list_to_string
from rorapp.helpers.veteran_desertion import (
    armies_facing_revolt,
    loyal_veterans_in_rebel_army,
)
from rorapp.models import AvailableAction, Faction, Game, Legion, Log, War


class RecallVeteransAction(ActionBase):
    NAME = "Recall veterans"
    POSITION = 3
    RESERVE = "Reserve forces"

    def is_allowed(
        self, game_state: GameStateLive | GameStateSnapshot, faction_id: int
    ) -> Optional[Faction]:
        if game_state.game.sub_phase in (
            Game.SubPhase.REBEL_END_GAME,
            Game.SubPhase.REBEL_LEGIONS_RELEASE,
        ):
            return None
        faction = game_state.get_faction(faction_id)
        if not faction or not loyal_veterans_in_rebel_army(game_state, faction_id):
            return None
        return faction

    def get_schema(
        self, snapshot: GameStateSnapshot, faction_id: int
    ) -> List[AvailableAction]:
        faction = self.is_allowed(snapshot, faction_id)
        if not faction:
            return []

        destinations: List[Dict[str, Any]] = [
            {"value": self.RESERVE, "name": self.RESERVE}
        ]
        destinations.extend(
            {"value": c.id, "object_class": "campaign", "id": c.id}
            for c in armies_facing_revolt(snapshot)
        )
        return [
            AvailableAction.objects.create(
                game=snapshot.game,
                faction=faction,
                base_name=self.NAME,
                position=self.POSITION,
                field_descriptors=[
                    {
                        "type": "multiselect",
                        "name": "Legions",
                        "options": [
                            {"value": l.id, "object_class": "legion", "id": l.id}
                            for l in loyal_veterans_in_rebel_army(snapshot, faction_id)
                        ],
                    },
                    {
                        "type": "select",
                        "name": "Destination",
                        "options": destinations,
                    },
                ],
            )
        ]

    def execute(
        self,
        game_id: int,
        faction_id: int,
        selection: Dict[str, Any],
        random_resolver: RandomResolver,
    ) -> ExecutionResult:
        snapshot = GameStateSnapshot(game_id)
        selected = selection.get("Legions")
        if not isinstance(selected, list) or not selected:
            return ExecutionResult(False, "Select at least one legion.")
        veterans = {
            str(l.id): l for l in loyal_veterans_in_rebel_army(snapshot, faction_id)
        }
        if any(str(i) not in veterans for i in selected):
            return ExecutionResult(False, "Invalid legion selected.")

        destination = selection.get("Destination")
        army = next(
            (c for c in armies_facing_revolt(snapshot) if str(c.id) == str(destination)),
            None,
        )
        if not army and destination != self.RESERVE:
            return ExecutionResult(False, "Invalid destination selected.")

        recalled = sorted(
            (veterans[i] for i in {str(i) for i in selected}), key=lambda l: l.number
        )
        for legion in recalled:
            legion.campaign = army
        Legion.objects.bulk_update(recalled, ["campaign"])
        update_revolt_strength(
            War.objects.get(
                game=game_id,
                primary_rebel__isnull=False,
                status=War.Status.ACTIVE,
            )
        )

        verb = "joined" if army else "returned to"
        target = army.display_name if army else "the reserve forces"
        Log.create_object(
            game_id,
            f"{unit_list_to_string(recalled, [])} deserted the rebel army and "
            f"{verb} {target}.",
        )
        return ExecutionResult(True)
