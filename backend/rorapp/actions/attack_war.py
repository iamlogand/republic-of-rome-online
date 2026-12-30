from typing import Any, Dict, List, Optional

from rorapp.actions.meta.base import ActionBase, ExecutionResult
from rorapp.classes.random_resolver import RandomResolver
from rorapp.game_state.game_state_snapshot import GameStateSnapshot
from rorapp.helpers.cold.rebel_end_game import attack_war
from rorapp.helpers.cold.rebel_victory import get_primary_rebel
from rorapp.helpers.hot.campaign_properties import is_rebel_army
from rorapp.helpers.hot.rebel_end_game import attackable_wars
from rorapp.models import AvailableAction, Faction, Game


class AttackWarAction(ActionBase):
    NAME = "Attack war"
    POSITION = 0

    @classmethod
    def is_allowed(
        cls, game_state: GameStateSnapshot, faction_id: int
    ) -> Optional[Faction]:
        if (
            game_state.game.phase != Game.Phase.COMBAT
            or game_state.game.sub_phase != Game.SubPhase.REBEL_END_GAME
            or not any(
                is_rebel_army(c)
                and c.commander
                and c.commander.faction_id == faction_id
                for c in game_state.campaigns
            )
        ):
            return None
        return game_state.get_faction(faction_id)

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

    @classmethod
    def execute(
        cls,
        game_id: int,
        faction_id: int,
        snapshot: GameStateSnapshot,
        selection: Dict[str, Any],
        random_resolver: RandomResolver,
    ) -> ExecutionResult:
        war = next(
            (
                w
                for w in attackable_wars(snapshot)
                if str(w.id) == str(selection.get("War"))
            ),
            None,
        )
        rebel = get_primary_rebel(game_id)
        if not war or not rebel:
            return ExecutionResult(False, "Invalid war selected.")
        attack_war(game_id, rebel, war, random_resolver)
        return ExecutionResult(True)
