import random
from typing import Any, Dict, Optional, List
from rorapp.actions.meta.base import ActionBase, ExecutionResult
from rorapp.classes.game_effect_item import GameEffect
from rorapp.classes.random_resolver import RandomResolver
from rorapp.classes.faction_status_item import FactionStatusItem
from rorapp.game_state.game_state_snapshot import GameStateSnapshot
from rorapp.actions.helpers.hot.senator_options import senator_option
from rorapp.helpers.hot.faction_senators import get_faction_senators
from rorapp.models import AvailableAction, Faction, Game, Log, Senator


class AttractKnightAction(ActionBase):
    NAME = "Attract Knight"
    POSITION = 0

    @classmethod
    def is_allowed(
        cls, game_state: GameStateSnapshot, faction_id: int
    ) -> Optional[Faction]:

        faction = game_state.get_faction(faction_id)
        if (
            faction
            and game_state.game.phase == Game.Phase.FORUM
            and game_state.game.sub_phase == Game.SubPhase.ATTRACT_KNIGHT
            and faction.has_status_item(FactionStatusItem.CURRENT_INITIATIVE)
        ):
            return faction
        return None

    @classmethod
    def get_schema(
        cls, snapshot: GameStateSnapshot, faction: Faction
    ) -> List[AvailableAction]:

        evil_omens_level = snapshot.game.count_effect(GameEffect.EVIL_OMENS)
        sender_senators = sorted(
            [
                s for s in get_faction_senators(snapshot.senators, faction.id)
                if s.location == "Rome"
                and s.talents >= evil_omens_level
            ],
            key=lambda s: s.family_name,
        )

        return [
            AvailableAction(
                game=snapshot.game,
                faction=faction,
                base_name=cls.NAME,
                position=cls.POSITION,
                field_descriptors=[
                    {
                        "type": "select",
                        "name": "Senator",
                        "options": [
                            senator_option(s, signals={"max_talents": s.talents})
                            for s in sender_senators
                        ],
                    },
                    {
                        "type": "number",
                        "name": "Talents",
                        "min": [evil_omens_level],
                        "max": [5 + evil_omens_level, "signal:max_talents"],
                        "signals": {"talents": "VALUE"},
                    },
                    {
                        "type": "chance",
                        "name": "Chance of success",
                        "dice": 1,
                        "target_min": 6,
                        "modifiers": [
                            "signal:talents",
                            -evil_omens_level,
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

        sender = selection["Senator"]
        talents = int(selection["Talents"])
        if talents < 0:
            return ExecutionResult(False, "Invalid Talents amount.")

        senator = Senator.objects.get(game=game_id, faction=faction_id, id=sender)

        # Only a senator in Rome may attract a knight (1.07.5)
        if not senator.alive or senator.location != "Rome":
            return ExecutionResult(False, "Senator is not in Rome.")

        # Spend talents
        senator.talents -= talents
        if senator.talents < 0:
            return ExecutionResult(False, "Not enough Talents.")

        # Dice roll
        game = Game.objects.get(id=game_id)
        evil_omens_level = game.count_effect(GameEffect.EVIL_OMENS)
        dice_roll = random_resolver.roll_dice()
        modified_dice_roll = dice_roll + talents - evil_omens_level
        guaranteed = (modified_dice_roll - dice_roll) + 1 >= 6

        if modified_dice_roll >= 6:
            senator.knights += 1
            if guaranteed and talents > 0:
                text = f"{senator.display_name} bought a Knight for {talents}T."
            else:
                text = f"{senator.display_name} successfully attracted a Knight{' for free' if talents == 0 else f', spending {talents}T'}."
            Log.create_object(game_id=game_id, text=text)
        else:
            Log.create_object(
                game_id=game_id,
                text=f"{senator.display_name} failed to attract a Knight{'' if talents == 0 else f', wasting {talents}T'}.",
            )
        senator.save()

        # Progress game
        game.sub_phase = Game.SubPhase.SPONSOR_GAMES
        game.save()

        return ExecutionResult(True)
