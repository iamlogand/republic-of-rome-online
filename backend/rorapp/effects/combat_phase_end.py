from collections import defaultdict
from typing import List
from rorapp.classes.game_effect_item import GameEffect
from rorapp.classes.random_resolver import RandomResolver
from rorapp.effects.meta.base import EffectBase, EffectResult
from rorapp.game_state.game_state_snapshot import GameStateSnapshot
from rorapp.helpers.hot.campaign_properties import is_land_victory, is_rebel_army
from rorapp.helpers.cold.hrao import set_hrao
from rorapp.effects.helpers.hot.revolt import rebel_unopposed
from rorapp.effects.helpers.cold.rhodian_alliance import end_rhodian_alliance
from rorapp.helpers.hot.text import format_list
from rorapp.models import Campaign, Fleet, Game, Legion, Log, Senator, War


class CombatPhaseEndEffect(EffectBase):
    PRIORITY = 10

    @classmethod
    def validate(cls, game_state: GameStateSnapshot) -> bool:
        return (
            game_state.game.phase == Game.Phase.COMBAT
            and game_state.game.sub_phase == Game.SubPhase.END
            and not rebel_unopposed(game_state)
        )

    @classmethod
    def execute(
        cls, game_id: int, snapshot: GameStateSnapshot, random_resolver: RandomResolver
    ) -> EffectResult:
        game = Game.objects.get(id=game_id)
        wars = (
            War.objects.filter(game=game_id)
            .exclude(status=War.Status.DEFEATED)
            .order_by("id")
        )
        campaigns = Campaign.objects.filter(game=game_id, dissolved=False).select_related(
            "commander", "master_of_horse", "war"
        )
        fleets = Fleet.objects.filter(game=game_id, destroyed=False)
        legions = Legion.objects.filter(game=game_id, destroyed=False)

        unprosecuted_war_names: List[str] = []

        campaigns_by_war = defaultdict(list)
        for c in campaigns:
            # Only Rome's own forces prosecute a war, never a rebel army (1.10.9)
            if not is_rebel_army(c):
                campaigns_by_war[c.war_id].append(c.id)

        for war in wars:

            # Identify unprosecuted wars
            campaign_ids = campaigns_by_war[war.id]
            if campaign_ids:
                surviving_fleet_count = fleets.filter(campaign__in=campaign_ids).count()
                surviving_legions = legions.filter(campaign__in=campaign_ids).exists()
            else:
                surviving_fleet_count = 0
                surviving_legions = False
            surviving_fleets = surviving_fleet_count > 0
            fleet_support_met = surviving_fleet_count >= war.fleet_support
            if war.status == War.Status.ACTIVE and not (
                (
                    war.fought_naval_battle
                    and (surviving_fleets or war.naval_strength == 0)
                )
                or (war.fought_land_battle and surviving_legions and fleet_support_met)
            ):
                war.unprosecuted = True
                unprosecuted_war_names.append(war.name)
            else:
                war.unprosecuted = False

            # Reset turn states
            war.reset_turn_states()

            war.save()

        # Log unprosecuted wars
        if unprosecuted_war_names:
            wars_with_the = [f"the {name}" for name in unprosecuted_war_names]
            log_text = (
                f"Rome has allowed {format_list(wars_with_the)} to be unprosecuted."
            )
            Log.create_object(game_id, log_text)

        if (
            game.has_effect(GameEffect.RHODIAN_ALLIANCE)
            and War.objects.filter(
                game=game_id, rhodian_alliance=True, status=War.Status.DEFEATED
            ).exists()
        ):
            end_rhodian_alliance(game)

        # Identify proconsuls and handle Dictator -> Proconsul conversion
        new_proconsuls = []
        returning_master_of_horse: List[Senator] = []
        campaigns_clearing_master_of_horse: List[Campaign] = []
        for campaign in campaigns:
            campaign.recently_deployed = False
            campaign.recently_reinforced = False
            # Only a Commander who survives a non-victorious battle becomes a
            # Proconsul (1.10.8), so neither a land victor awaiting his
            # declaration nor a rebel marching on Rome does (1.11.3)
            if is_land_victory(campaign) or is_rebel_army(campaign):
                continue
            commander = campaign.commander
            if commander and not commander.has_title(Senator.Title.PROCONSUL):
                if commander.has_title(Senator.Title.DICTATOR):
                    commander.remove_title(Senator.Title.DICTATOR)
                commander.add_title(Senator.Title.PROCONSUL)
                commander.add_title(Senator.Title.PRIOR_CONSUL)
                commander.remove_title(Senator.Title.ROME_CONSUL)
                commander.remove_title(Senator.Title.FIELD_CONSUL)
                new_proconsuls.append(commander)
            # Return Master of Horse to Rome when Dictator becomes Proconsul
            if campaign.master_of_horse:
                master_of_horse = campaign.master_of_horse
                master_of_horse.location = "Rome"
                returning_master_of_horse.append(master_of_horse)
                campaign.master_of_horse = None
                campaigns_clearing_master_of_horse.append(campaign)
                Log.create_object(
                    game_id,
                    f"{master_of_horse.display_name} returned to Rome as the Dictator became a Proconsul.",
                )
        if new_proconsuls:
            Senator.objects.bulk_update(new_proconsuls, ["titles"])
        if returning_master_of_horse:
            Senator.objects.bulk_update(returning_master_of_horse, ["location"])
        if campaigns_clearing_master_of_horse:
            Campaign.objects.bulk_update(campaigns_clearing_master_of_horse, ["master_of_horse"])
        if campaigns:
            Campaign.objects.bulk_update(
                campaigns, ["recently_deployed", "recently_reinforced"]
            )

        # Set HRAO
        set_hrao(game_id)

        # Progress game
        game.phase = Game.Phase.REVOLUTION
        game.sub_phase = Game.SubPhase.START
        game.save()
        return EffectResult()
