from typing import Any, Dict, List, Optional

from rorapp.actions.meta.action_base import ActionBase
from rorapp.actions.meta.execution_result import ExecutionResult
from rorapp.classes.pending_decision_description import PendingDecisionDescription
from rorapp.classes.random_resolver import RandomResolver
from rorapp.game_state.game_state_live import GameStateLive
from rorapp.game_state.game_state_snapshot import GameStateSnapshot
from rorapp.helpers.rebel_end_game import attack_war, attackable_wars
from rorapp.helpers.rebel_victory import get_primary_rebel
from rorapp.models import AvailableAction, Faction, Game


class AttackWarAction(ActionBase):
    NAME = "Attack war"
    POSITION = 0

    def is_allowed(
        self, game_state: GameStateLive | GameStateSnapshot, faction_id: int
    ) -> Optional[Faction]:
        if (
            game_state.game.phase != Game.Phase.COMBAT
            or game_state.game.sub_phase != Game.SubPhase.REBEL_END_GAME
            or not any(
                c.rebel_army and c.commander and c.commander.faction_id == faction_id
                for c in game_state.campaigns
            )
        ):
            return None
        return game_state.get_faction(faction_id)

    def get_schema(
        self, snapshot: GameStateSnapshot, faction_id: int
    ) -> List[AvailableAction]:
        faction = self.is_allowed(snapshot, faction_id)
        if not faction:
            return []
        return [
            AvailableAction.objects.create(
                game=snapshot.game,
                faction=faction,
                base_name=self.NAME,
                position=self.POSITION,
                field_descriptors=[
                    {
                        "type": "select",
                        "name": "War",
                        "options": [
                            {"value": w.id, "object_class": "war", "id": w.id}
                            for w in attackable_wars(snapshot)
                        ],
                    },
                ],
            )
        ]

    def get_pending_decision(
        self, snapshot: GameStateSnapshot, faction_id: int
    ) -> Optional[str]:
        return PendingDecisionDescription.CHOOSE_WAR_TO_ATTACK

    def execute(
        self,
        game_id: int,
        faction_id: int,
        selection: Dict[str, Any],
        random_resolver: RandomResolver,
    ) -> ExecutionResult:
        war = next(
            (
                w
                for w in attackable_wars(GameStateSnapshot(game_id))
                if str(w.id) == str(selection.get("War"))
            ),
            None,
        )
        rebel = get_primary_rebel(game_id)
        if not war or not rebel:
            return ExecutionResult(False, "Invalid war selected.")
        attack_war(game_id, rebel, war, random_resolver)
        return ExecutionResult(True)
