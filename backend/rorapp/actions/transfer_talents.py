from typing import Any, Dict, Optional, List
from rorapp.actions.meta.base import ActionBase
from rorapp.actions.meta.execution_result import ExecutionResult
from rorapp.classes.random_resolver import RandomResolver
from rorapp.game_state.game_state_live import GameStateLive
from rorapp.game_state.game_state_snapshot import GameStateSnapshot
from rorapp.models import AvailableAction, Faction, Game, Log, Senator


class TransferTalentsAction(ActionBase):
    NAME = "Transfer talents"
    POSITION = 1

    @classmethod
    def is_allowed(
        cls, game_state: GameStateLive | GameStateSnapshot, faction_id: int
    ) -> Optional[Faction]:

        faction = game_state.get_faction(faction_id)
        if (
            faction
            and game_state.game.phase == Game.Phase.REVENUE
            and game_state.game.sub_phase == Game.SubPhase.REDISTRIBUTION
        ):
            total_talents = (
                sum(
                    s.talents
                    for s in game_state.senators
                    if s.faction
                    and s.faction.id == faction.id
                    and s.alive
                    and not s.rebel
                    and not s.captive
                )
                + faction.treasury
            )
            has_other_faction_senators = any(
                s.alive and not s.rebel and not s.captive
                for s in game_state.senators
                if s.faction and s.faction.id != faction.id
            )
            if total_talents > 0 and has_other_faction_senators:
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
                ],
                key=lambda s: s.family_name,
            )
            sender_options = [
                {
                    "value": f"senator:{s.id}",
                    "object_class": "senator",
                    "id": s.id,
                    "signals": {
                        "max_talents": s.talents,
                        "sender": s.id,
                    },
                }
                for s in sender_senators
            ]
            if faction.treasury > 0:
                sender_options.append(
                    {
                        "value": "Faction treasury",
                        "name": "Faction treasury",
                        "signals": {
                            "max_talents": faction.treasury,
                            "sender": "faction_treasury",
                        },
                    }
                )
            recipient_senators = sorted(
                [
                    s
                    for s in snapshot.senators
                    if s.alive
                    and not s.rebel
                    and not s.captive
                    and s.faction
                    and s.faction.id != faction.id
                ],
                key=lambda x: x.name,
            )

            return [
                AvailableAction.objects.create(
                    game=snapshot.game,
                    faction=faction,
                    base_name=cls.NAME,
                    position=cls.POSITION,
                    field_descriptors=[
                        {"type": "select", "name": "Sender", "options": sender_options},
                        {
                            "type": "select",
                            "name": "Recipient",
                            "group_by": "faction",
                            "options": [
                                {
                                    "value": f"senator:{s.id}",
                                    "object_class": "senator",
                                    "id": s.id,
                                }
                                for s in recipient_senators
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
        return []

    @classmethod
    def execute(
        cls,
        game_id: int,
        faction_id: int,
        selection: Dict[str, Any],
        random_resolver: RandomResolver,
    ) -> ExecutionResult:

        game = Game.objects.get(id=game_id)
        talents = int(selection["Talents"])
        faction = Faction.objects.get(game=game_id, id=faction_id)

        # Take talents from sender
        sender_id = selection["Sender"]
        if sender_id == "Faction treasury":
            if talents > faction.treasury:
                return ExecutionResult(False)
            faction.treasury -= talents
            faction.save()
        elif sender_id.startswith("senator:"):
            sender = Senator.objects.get(
                game=game_id, faction=faction_id, id=sender_id.split(":")[1]
            )
            if talents > sender.talents or sender.rebel or sender.captive:
                return ExecutionResult(False)
            sender.talents -= talents
            sender.save()
        else:
            return ExecutionResult(False)

        # Give talents to recipient
        recipient_id = selection["Recipient"]
        if recipient_id == "Faction treasury":
            return ExecutionResult(False)
        elif recipient_id.startswith("senator:"):
            recipient = Senator.objects.get(game=game_id, id=recipient_id.split(":")[1])
            if recipient.faction and recipient.faction.id == faction_id:
                return ExecutionResult(False)
            if recipient.rebel or recipient.captive:
                return ExecutionResult(False)
            if not recipient.faction:
                return ExecutionResult(False)
            recipient.talents += talents
            recipient.save()

            Log.create_object(
                game_id=game.id,
                text=f"{faction.display_name} transferred {talents}T to {recipient.faction.display_name}.",
            )
        else:
            return ExecutionResult(False)

        return ExecutionResult(True)
