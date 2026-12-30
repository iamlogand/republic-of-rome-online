from rorapp.classes.random_resolver import RandomResolver
from rorapp.effects.meta.base import EffectBase, EffectResult
from rorapp.game_state.game_state_snapshot import GameStateSnapshot
from rorapp.effects.helpers.cold.resolve_combat import resolve_combat
from rorapp.models import Campaign, Game, Senator, War


class CombatResolutionEffect(EffectBase):
    PRIORITY = 10

    @classmethod
    def validate(cls, game_state: GameStateSnapshot) -> bool:
        return (
            game_state.game.phase == Game.Phase.COMBAT
            and game_state.game.sub_phase == Game.SubPhase.RESOLUTION
            and not any(c.imminent for c in game_state.campaigns)
            and not any(
                s.has_status_item(Senator.StatusItem.CONSIDERING_LAND_BATTLE)
                for s in game_state.senators
            )
            and not game_state.game.rebel_defeated_senate
        )

    @classmethod
    def execute(
        cls, game_id: int, snapshot: GameStateSnapshot, random_resolver: RandomResolver
    ) -> EffectResult:
        game = Game.objects.get(id=game_id)
        campaigns = Campaign.objects.filter(game=game.id, dissolved=False).order_by("id")
        wars = (
            War.objects.filter(game=game.id)
            .exclude(status=War.Status.DEFEATED)
            .order_by("id")
        )

        # Identify wars in order of resolution
        last_campaigns = []
        for war in wars:
            last_campaign = campaigns.filter(war=war).last()
            if last_campaign:
                last_campaigns.append(last_campaign)
        ordered_last_campaigns = sorted(last_campaigns, key=lambda c: c.id)
        ordered_wars = []
        for campaign in ordered_last_campaigns:
            if campaign.war:
                ordered_wars.append(campaign.war)

        # Resolve battles
        for war in ordered_wars:
            pending_campaigns = Campaign.objects.filter(
                game=game_id, war=war, dissolved=False, pending=True
            )
            if not pending_campaigns:
                continue

            if len(pending_campaigns) == 1:
                current_campaign = pending_campaigns.first()
                if not current_campaign:
                    return EffectResult(executed=False)

                resolve_combat(game.id, current_campaign.id, random_resolver)

                # A rebel's win is decided immediately after the battle (1.12.3)
                game.refresh_from_db()
                if game.rebel_defeated_senate:
                    return EffectResult()

                if any(
                    s.has_status_item(Senator.StatusItem.CONSIDERING_LAND_BATTLE)
                    for s in Senator.objects.filter(game=game_id)
                ):
                    return EffectResult()
            else:
                for campaign in pending_campaigns:
                    campaign.imminent = True
                Campaign.objects.bulk_update(pending_campaigns, ["imminent"])
                return EffectResult()  # Exit so commanders can determine resolution order before progressing

        # Progress game
        game.refresh_from_db()
        game.sub_phase = Game.SubPhase.END
        game.save()
        return EffectResult()
