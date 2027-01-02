from django.db.models import Count, Q

from rorapp.classes.concession import Concession
from rorapp.classes.faction_status_item import FactionStatusItem
from rorapp.classes.game_effect_item import GameEffect
from rorapp.classes.random_resolver import RandomResolver
from rorapp.effects.meta.base import EffectBase, EffectResult
from rorapp.game_state.game_state_snapshot import GameStateSnapshot
from rorapp.helpers.cold.active_motion import clear_unsubmitted_motions
from rorapp.helpers.hot.campaign_properties import get_campaign_display_name
from rorapp.helpers.hot.text import to_sentence_case
from rorapp.models import (
    Campaign,
    Faction,
    Fleet,
    Game,
    Legion,
    Log,
    Measure,
    Motion,
    Province,
    Senator,
    War,
)


class SenatePhaseEndEffect(EffectBase):
    PRIORITY = 10

    @classmethod
    def validate(cls, game_state: GameStateSnapshot) -> bool:
        return (
            game_state.game.phase == Game.Phase.SENATE
            and game_state.game.sub_phase == Game.SubPhase.END
            and not game_state.game.has_effect(GameEffect.NEW_ALLIANCE)
        )

    @classmethod
    def execute(
        cls, game_id: int, snapshot: GameStateSnapshot, random_resolver: RandomResolver
    ) -> EffectResult:

        campaigns = (
            Campaign.objects.filter(game=game_id, dissolved=False)
            .exclude(war__status=War.Status.DEFEATED)
            .exclude(commander__rebel=True)
            .annotate(
                legion_count=Count(
                    "legions",
                    filter=Q(legions__destroyed=False),
                    distinct=True,
                ),
                fleet_count=Count(
                    "fleets",
                    filter=Q(fleets__destroyed=False),
                    distinct=True,
                ),
            )
            .select_related("war", "commander", "master_of_horse")
        )
        for campaign in campaigns:
            war = campaign.war
            base_log_text = f"{to_sentence_case(get_campaign_display_name(campaign))} was automatically recalled from the {war.name}"

            recall = False

            if campaign.commander is None:
                recall = True
                Log.create_object(
                    game_id=game_id,
                    text=base_log_text + " because there was no commander.",
                )
            elif war.naval_strength == 0:
                if campaign.legion_count == 0:
                    recall = True
                    Log.create_object(
                        game_id=game_id,
                        text=base_log_text
                        + " because no Legions were present for the land battle.",
                    )

                elif not war.has_required_fleets(campaign.fleet_count):
                    recall = True
                    Log.create_object(
                        game_id=game_id,
                        text=base_log_text
                        + " due to insufficient Fleet support for the land battle.",
                    )
            else:
                if not war.has_required_fleets(campaign.fleet_count):
                    recall = True
                    Log.create_object(
                        game_id=game_id,
                        text=base_log_text
                        + " because no Fleets were present for the naval battle.",
                    )

            if recall:
                master_of_horse = campaign.master_of_horse
                Legion.objects.filter(campaign=campaign).update(campaign=None)
                Fleet.objects.filter(campaign=campaign).update(campaign=None)
                campaign.dissolved = True
                campaign.save(update_fields=["dissolved"])
                if campaign.commander:
                    commander = campaign.commander
                    commander.location = "Rome"
                    commander.remove_title(Senator.Title.PROCONSUL)
                    commander.save()
                if master_of_horse:
                    master_of_horse.location = "Rome"
                    master_of_horse.save()

        senators = Senator.objects.filter(game=game_id)
        for senator in senators:
            senator.remove_status_item(Senator.StatusItem.STEPPED_DOWN)
        Senator.objects.bulk_update(senators, ["status_items"])

        game = Game.objects.get(id=game_id)

        no_active_bills = (
            game.count_effect(GameEffect.LAND_BILL_1) == 0
            and game.count_effect(GameEffect.LAND_BILL_2) == 0
            and game.count_effect(GameEffect.LAND_BILL_3) == 0
        )
        if no_active_bills:
            for senator in Senator.objects.filter(game=game_id):
                if senator.has_concession(Concession.LAND_COMMISSIONER):
                    senator.remove_concession(Concession.LAND_COMMISSIONER)
                    senator.save()
                    game.add_concession(Concession.LAND_COMMISSIONER)
                    Log.create_object(
                        game_id,
                        f"With no Land Bill in effect, {senator.display_name} lost the {Concession.LAND_COMMISSIONER.display_name} Concession.",
                    )

        # Reset the recruitment restrictions that only last a senate phase (1.09.63)
        Legion.objects.filter(game=game_id, destroyed=False, recently_raised=True).update(
            recently_raised=False
        )
        Fleet.objects.filter(game=game_id, destroyed=False, recently_raised=True).update(
            recently_raised=False
        )
        # A governor may not be recalled on the turn he was elected (1.09.52)
        Province.objects.filter(game=game_id, recently_elected=True).update(
            recently_elected=False
        )

        # Assassinations are no longer possible once the senate is adjourned (1.09.71)
        factions = list(Faction.objects.filter(game=game_id))
        for faction in factions:
            faction.remove_status_item(FactionStatusItem.ATTEMPTED_ASSASSINATION)
            faction.remove_status_item(FactionStatusItem.ASSASSINATION_TARGETED)
        Faction.objects.bulk_update(factions, ["status_items"])

        # Unfinished drafts must not appear as editable motions in later turns.
        clear_unsubmitted_motions(game)

        # Release the nomination lock, since Consul for Life may only be
        # proposed once per turn (1.09.821).  Shift consul-for-life motions
        # to a past turn so is_consul_for_life_proposed() no longer matches.
        Motion.objects.filter(
            game=game,
            turn=game.turn,
            measures__type=Measure.Type.NOMINATE_CONSUL_FOR_LIFE,
        ).update(turn=game.turn - 1)

        game.rhodian_alliance_rejectable = False

        game.phase = Game.Phase.COMBAT
        game.sub_phase = Game.SubPhase.START
        game.save()

        return EffectResult()
