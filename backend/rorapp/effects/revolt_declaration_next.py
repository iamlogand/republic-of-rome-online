from django.conf import settings

from rorapp.classes.faction_status_item import FactionStatusItem
from rorapp.classes.random_resolver import RandomResolver
from rorapp.effects.meta.base import EffectBase, EffectResult
from rorapp.game_state.game_state_snapshot import GameStateSnapshot
from rorapp.helpers.hot.campaign_properties import is_land_victory
from rorapp.helpers.hot.revolt import land_victors_in_declaration_order
from rorapp.models import Game


class RevoltDeclarationNextEffect(EffectBase):
    PRIORITY = 10

    """Hand the decision to the next land victor's faction (1.11.3)."""

    @classmethod
    def validate(cls, game_state: GameStateSnapshot) -> bool:
        return (
            game_state.game.phase == Game.Phase.REVOLUTION
            and game_state.game.sub_phase == Game.SubPhase.REVOLT_DECLARATION
            and settings.FEATURE_FLAGS.get("civil_war", False)
            and any(is_land_victory(c) for c in game_state.campaigns)
            and not any(
                f.has_status_item(FactionStatusItem.AWAITING_DECISION)
                for f in game_state.factions
            )
        )

    @classmethod
    def execute(
        cls, game_id: int, snapshot: GameStateSnapshot, random_resolver: RandomResolver
    ) -> EffectResult:
        victors = land_victors_in_declaration_order(snapshot)
        commander = victors[0].commander
        assert commander is not None and commander.faction is not None
        faction = commander.faction
        faction.add_status_item(FactionStatusItem.AWAITING_DECISION)
        faction.save()
        return EffectResult()
