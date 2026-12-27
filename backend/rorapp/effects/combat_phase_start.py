from rorapp.classes.random_resolver import RandomResolver
from rorapp.effects.meta.base import EffectBase, EffectResult
from rorapp.game_state.game_state_snapshot import GameStateSnapshot
from rorapp.models import Campaign, Game, War


class CombatPhaseStartEffect(EffectBase):
    PRIORITY = 10

    @classmethod
    def validate(cls, game_state: GameStateSnapshot) -> bool:
        return (
            game_state.game.phase == Game.Phase.COMBAT
            and game_state.game.sub_phase == Game.SubPhase.START
        )

    @classmethod
    def execute(
        cls, game_id: int, snapshot: GameStateSnapshot, random_resolver: RandomResolver
    ) -> EffectResult:
        game = Game.objects.get(id=game_id)
        campaigns = (
            Campaign.objects.filter(game=game.id, dissolved=False)
            .exclude(war__status=War.Status.DEFEATED)
            .exclude(commander__rebel=True)
            .order_by("id")
        )

        # Set campaigns to pending
        for campaign in campaigns:
            campaign.pending = True
        Campaign.objects.bulk_update(campaigns, ["pending"])

        # Progress game
        game.sub_phase = Game.SubPhase.RESOLUTION
        game.save()
        return EffectResult()
