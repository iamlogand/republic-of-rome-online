from typing import Any, Dict, Optional, List
from rorapp.actions.meta.base import ActionBase
from rorapp.actions.meta.execution_result import ExecutionResult
from rorapp.classes.random_resolver import RandomResolver
from rorapp.game_state.game_state_live import GameStateLive
from rorapp.game_state.game_state_snapshot import GameStateSnapshot
from rorapp.models import AvailableAction, Faction, Game, Log, Senator


class ContributeAction(ActionBase):
    NAME = "Contribute"
    POSITION = 2

    @classmethod
    def is_allowed(
        cls, game_state: GameStateLive | GameStateSnapshot, faction_id: int
    ) -> Optional[Faction]:

        faction = game_state.get_faction(faction_id)
        if (
            faction
            and game_state.game.phase == Game.Phase.REVENUE
            and game_state.game.sub_phase == Game.SubPhase.REDISTRIBUTION
            and sum(
                s.talents
                for s in game_state.senators
                if s.faction
                and s.faction.id == faction.id
                and s.alive
                and not s.rebel
                and not s.captive
                and not s.has_status_item(Senator.StatusItem.CONTRIBUTED)
            )
            > 0
        ):
            return faction
        return None

    @classmethod
    def get_schema(
        cls, snapshot: GameStateSnapshot, faction_id: int
    ) -> List[AvailableAction]:

        faction = cls.is_allowed(snapshot, faction_id)
        if faction:
            sender_senators = sorted(
                [
                    s
                    for s in snapshot.senators
                    if s.faction
                    and s.faction.id == faction.id
                    and s.alive
                    and not s.rebel
                    and not s.captive
                    and s.talents > 0
                    and not s.has_status_item(Senator.StatusItem.CONTRIBUTED)
                ],
                key=lambda s: s.family_name,
            )

            return [AvailableAction.objects.create(
                game=snapshot.game,
                faction=faction,
                base_name=cls.NAME,
                position=cls.POSITION,
                field_descriptors=[
                    {
                        "type": "select",
                        "name": "Contributor",
                        "options": [
                            {
                                "value": s.id,
                                "object_class": "senator",
                                "id": s.id,
                                "signals": {"max_talents": s.talents},
                            }
                            for s in sender_senators
                        ],
                    },
                    {
                        "type": "number",
                        "name": "Talents",
                        "min": [1],
                        "max": ["signal:max_talents"],
                    },
                ],
            )]
        return []

    @classmethod
    def execute(
        cls,
        game_id: int,
        faction_id: int,
        selection: Dict[str, Any],
        random_resolver: RandomResolver,
    ) -> ExecutionResult:

        talents = int(selection["Talents"])

        # Take talents from sender
        senator_id = selection["Contributor"]
        senator = Senator.objects.get(game=game_id, faction=faction_id, id=senator_id)
        if (
            talents > senator.talents
            or senator.rebel
            or senator.captive
            or senator.has_status_item(Senator.StatusItem.CONTRIBUTED)
        ):
            return ExecutionResult(False)
        senator.talents -= talents

        # Award influence
        influence_gain = 0
        if talents >= 50:
            influence_gain = 7
        elif talents >= 25:
            influence_gain = 3
        elif talents >= 10:
            influence_gain = 1
        senator.influence += influence_gain

        # Prevent further contributions
        senator.add_status_item(Senator.StatusItem.CONTRIBUTED)
        senator.save()

        # Give talents to the State treasury
        game = Game.objects.get(id=game_id)
        game.state_treasury += talents
        game.save()

        message = (
            f"{senator.display_name} contributed {talents}T to the State treasury."
        )
        if influence_gain > 0:
            message += f" He gained {influence_gain} influence."
        Log.create_object(
            game_id=game.id,
            text=message,
        )

        return ExecutionResult(True)
