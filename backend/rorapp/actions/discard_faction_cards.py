from typing import Any, Dict, List, Optional

from rorapp.actions.meta.base import ActionBase, ExecutionResult
from rorapp.classes.random_resolver import RandomResolver
from rorapp.game_state.game_state_snapshot import GameStateSnapshot
from rorapp.helpers.hot.faction_cards import (
    count_excess_faction_cards,
    describe_faction_cards,
    get_card_display_name,
)
from rorapp.helpers.hot.text import pluralize
from rorapp.models import AvailableAction, Faction, Game, Log


class DiscardFactionCardsAction(ActionBase):
    NAME = "Discard faction cards"
    POSITION = 0
    CARDS_FIELD = "Faction cards to discard"

    @classmethod
    def is_allowed(
        cls, game_state: GameStateSnapshot, faction_id: int
    ) -> Optional[Faction]:
        faction = game_state.get_faction(faction_id)
        if (
            faction
            and game_state.game.phase == Game.Phase.REVOLUTION
            and game_state.game.sub_phase == Game.SubPhase.FACTION_CARD_DISCARD
            and count_excess_faction_cards(faction) > 0
        ):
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
                field_descriptors=[
                    {
                        "type": "multiselect",
                        "name": cls.CARDS_FIELD,
                        # A hand can hold several copies of the same card
                        "options": [
                            {"value": index, "name": get_card_display_name(card)}
                            for index, card in enumerate(faction.cards)
                        ],
                        "required_count": count_excess_faction_cards(faction),
                    }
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
        faction = Faction.objects.get(game=game_id, id=faction_id)
        required_count = count_excess_faction_cards(faction)

        selected = selection.get(cls.CARDS_FIELD)
        if not isinstance(selected, list):
            return ExecutionResult(False, "Select the faction cards to discard.")

        valid_indexes = {str(index): index for index in range(len(faction.cards))}
        indexes = {valid_indexes.get(str(value)) for value in selected}
        if None in indexes:
            return ExecutionResult(False, "Invalid faction card selection.")
        if len(selected) != required_count or len(indexes) != required_count:
            return ExecutionResult(
                False, f"Select exactly {pluralize(required_count, 'faction card')}."
            )

        discarded = [c for i, c in enumerate(faction.cards) if i in indexes]
        faction.cards = [c for i, c in enumerate(faction.cards) if i not in indexes]
        faction.save(update_fields=["cards"])

        Log.create_object(
            game_id,
            f"{faction.display_name} discarded {describe_faction_cards(discarded)}.",
        )
        return ExecutionResult(True)
