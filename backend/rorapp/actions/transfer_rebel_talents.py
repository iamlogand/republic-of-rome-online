from typing import Any, Dict, List, Optional

from rorapp.actions.meta.action_base import ActionBase
from rorapp.actions.meta.execution_result import ExecutionResult
from rorapp.classes.faction_status_item import FactionStatusItem
from rorapp.classes.random_resolver import RandomResolver
from rorapp.game_state.game_state_live import GameStateLive
from rorapp.game_state.game_state_snapshot import GameStateSnapshot
from rorapp.models import AvailableAction, Faction, Game, Senator


def _free_rebels(
    game_state: GameStateLive | GameStateSnapshot, faction_id: int
) -> List[Senator]:
    return sorted(
        (
            s
            for s in game_state.senators
            if s.faction_id == faction_id and s.alive and s.rebel and not s.captive
        ),
        key=lambda s: s.family_name,
    )


class TransferRebelTalentsAction(ActionBase):
    NAME = "Transfer rebel talents"
    POSITION = 1

    def is_allowed(
        self, game_state: GameStateLive | GameStateSnapshot, faction_id: int
    ) -> Optional[Faction]:
        faction = game_state.get_faction(faction_id)
        if (
            not faction
            or game_state.game.phase != Game.Phase.REVENUE
            or game_state.game.sub_phase != Game.SubPhase.REDISTRIBUTION
            or faction.has_status_item(FactionStatusItem.DONE)
        ):
            return None
        rebels = _free_rebels(game_state, faction_id)
        if len(rebels) < 2 or not any(s.talents > 0 for s in rebels):
            return None
        return faction

    def get_schema(
        self, snapshot: GameStateSnapshot, faction_id: int
    ) -> List[AvailableAction]:
        faction = self.is_allowed(snapshot, faction_id)
        if not faction:
            return []
        rebels = _free_rebels(snapshot, faction_id)
        return [
            AvailableAction.objects.create(
                game=snapshot.game,
                faction=faction,
                base_name=self.NAME,
                position=self.POSITION,
                field_descriptors=[
                    {
                        "type": "select",
                        "name": "Sender",
                        "options": [
                            {
                                "value": s.id,
                                "object_class": "senator",
                                "id": s.id,
                                "signals": {"max_talents": s.talents, "sender": s.id},
                            }
                            for s in rebels
                            if s.talents > 0
                        ],
                    },
                    {
                        "type": "select",
                        "name": "Recipient",
                        "options": [
                            {
                                "value": s.id,
                                "object_class": "senator",
                                "id": s.id,
                                "conditions": [
                                    {
                                        "value1": "signal:sender",
                                        "operation": "!=",
                                        "value2": s.id,
                                    }
                                ],
                            }
                            for s in rebels
                        ],
                    },
                    {
                        "type": "number",
                        "name": "Talents",
                        "min": [1],
                        "max": ["signal:max_talents"],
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
        rebels = {
            str(s.id): s for s in _free_rebels(GameStateSnapshot(game_id), faction_id)
        }
        sender = rebels.get(str(selection.get("Sender")))
        recipient = rebels.get(str(selection.get("Recipient")))
        if not sender or not recipient or sender.id == recipient.id:
            return ExecutionResult(False, "Select two different rebels.")
        talents = str(selection.get("Talents"))
        if not talents.isdecimal() or not 1 <= int(talents) <= sender.talents:
            return ExecutionResult(False, "Invalid number of talents.")

        sender.talents -= int(talents)
        recipient.talents += int(talents)
        Senator.objects.bulk_update([sender, recipient], ["talents"])
        return ExecutionResult(True)
