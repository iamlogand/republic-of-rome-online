from django.conf import settings

from rorapp.classes.random_resolver import RandomResolver
from rorapp.effects.meta.base import EffectBase, EffectResult
from rorapp.game_state.game_state_snapshot import GameStateSnapshot
from rorapp.helpers.hot.campaign_properties import is_land_victory
from rorapp.helpers.cold.hrao import set_hrao
from rorapp.helpers.cold.lay_down_command import lay_down_command
from rorapp.models import Campaign, Game, War


class LayDownCommandEffect(EffectBase):
    PRIORITY = 10

    @classmethod
    def validate(cls, game_state: GameStateSnapshot) -> bool:
        return (
            game_state.game.phase == Game.Phase.REVOLUTION
            and game_state.game.sub_phase == Game.SubPhase.REVOLT_DECLARATION
            and not settings.FEATURE_FLAGS.get("civil_war")
            and any(is_land_victory(c) for c in game_state.campaigns)
        )

    @classmethod
    def execute(
        cls, game_id: int, snapshot: GameStateSnapshot, random_resolver: RandomResolver
    ) -> EffectResult:
        campaigns = (
            Campaign.objects.filter(game=game_id, dissolved=False, war__status=War.Status.DEFEATED)
            .select_related("commander", "master_of_horse")
            .order_by("id")
        )
        for campaign in campaigns:
            lay_down_command(campaign)
        set_hrao(game_id)
        return EffectResult()
