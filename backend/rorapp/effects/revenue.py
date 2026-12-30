from rorapp.classes.concession import GRAIN_CONCESSION_REVENUE, Concession
from rorapp.classes.game_effect_item import GameEffect
from rorapp.classes.random_resolver import RandomResolver
from rorapp.effects.meta.base import EffectBase, EffectResult
from rorapp.game_state.game_state_snapshot import GameStateSnapshot
from rorapp.effects.helpers.cold.rebel_maintenance import pay_rebel_maintenance
from rorapp.helpers.hot.game_data import load_provinces
from rorapp.helpers.hot.text import format_list, pluralize
from rorapp.models import Faction, Game, Log, Province, Senator, War


class RevenueEffect(EffectBase):
    PRIORITY = 10

    @classmethod
    def validate(cls, game_state: GameStateSnapshot) -> bool:
        return (
            game_state.game.phase == Game.Phase.REVENUE
            and game_state.game.sub_phase == Game.SubPhase.START
        )

    @classmethod
    def execute(
        cls, game_id: int, snapshot: GameStateSnapshot, random_resolver: RandomResolver
    ) -> EffectResult:

        game = Game.objects.get(id=game_id)

        # Rome earns revenue
        game.state_treasury += 100
        debits_descriptions = []

        active_war_count = game.wars.filter(status=War.Status.ACTIVE).count()
        active_war_cost = active_war_count * 20
        game.state_treasury -= active_war_cost
        if active_war_cost > 0:
            debits_descriptions.append(
                f"{active_war_cost}T on {pluralize(active_war_count, 'active war')}"
            )

        legions_count = game.legions.filter(destroyed=False).exclude(campaign__commander__rebel=True).count()
        legions_cost = 2 * legions_count
        game.state_treasury -= legions_cost
        if legions_cost > 0:
            debits_descriptions.append(
                f"{legions_cost}T on maintaining {pluralize(legions_count, 'legion')}"
            )

        fleets_count = game.fleets.filter(destroyed=False).count()
        fleets_cost = 2 * fleets_count
        game.state_treasury -= fleets_cost
        if fleets_cost > 0:
            debits_descriptions.append(
                f"{fleets_cost}T on maintaining {pluralize(fleets_count, 'fleet')}"
            )

        land_bill_1_count = game.count_effect(GameEffect.LAND_BILL_1)
        land_bill_2_count = game.count_effect(GameEffect.LAND_BILL_2)
        land_bill_3_count = game.count_effect(GameEffect.LAND_BILL_3)
        land_bill_cost = (
            land_bill_1_count * 20 + land_bill_2_count * 5 + land_bill_3_count * 10
        )
        if land_bill_cost > 0:
            game.state_treasury -= land_bill_cost
            debits_descriptions.append(
                f"{land_bill_cost}T on {pluralize(land_bill_1_count + land_bill_2_count + land_bill_3_count, 'land bill')}"
            )
            if land_bill_1_count > 0:
                game.remove_effect(GameEffect.LAND_BILL_1)

        state_text = "The State earned 100T of revenue"
        if debits_descriptions:
            state_text += f" and spent {format_list(debits_descriptions)}"
        state_text += "."
        Log.create_object(game_id=game.id, text=state_text)

        # Governors collect taxes for the State (1.06.51)
        province_data = load_provinces()
        evil_omens_level = game.count_effect(GameEffect.EVIL_OMENS)
        total_taxes = 0
        tax_details = []
        for province in Province.objects.filter(
            game=game_id, governor__isnull=False
        ).order_by("name"):
            side = "developed" if province.developed else "undeveloped"
            taxes = (
                random_resolver.roll_dice_expression(
                    province_data[province.name][side]["state"]
                )
                - evil_omens_level
            )
            total_taxes += taxes
            if taxes >= 0:
                tax_details.append(f"{province.name} paid {taxes}T.")
            else:
                tax_details.append(f"{province.name} cost {-taxes}T.")
        if tax_details:
            game.state_treasury += total_taxes
            if total_taxes >= 0:
                tax_text = f"The State collected {total_taxes}T of provincial revenue."
            else:
                tax_text = f"The State spent {-total_taxes}T subsidising its provinces."
            Log.create_object(game_id=game.id, text=tax_text, details=tax_details)

        allied_enthusiasm_level = game.count_effect(GameEffect.ALLIED_ENTHUSIASM)
        if allied_enthusiasm_level > 0:
            enthusiasm_bonus = 75 if allied_enthusiasm_level >= 2 else 50
            game.state_treasury += enthusiasm_bonus
            game.remove_effect(GameEffect.ALLIED_ENTHUSIASM)
            Log.create_object(
                game_id=game.id,
                text=f"The State received an additional {enthusiasm_bonus}T due to {'extreme ' if allied_enthusiasm_level >= 2 else ''}allied enthusiasm.",
            )

        # Senators earn personal revenue
        factions = Faction.objects.filter(game=game_id).order_by("position")
        for faction in factions:
            senators = Senator.objects.filter(
                game=game_id,
                faction=faction,
                alive=True,
                rebel=False,
                captor__isnull=True,
            )
            revenue = 0
            for senator in senators:
                if senator.has_title(Senator.Title.FACTION_LEADER):
                    senator.talents += 3
                    revenue += 3
                else:
                    senator.talents += 1
                    revenue += 1

                senator.talents += senator.knights
                revenue += senator.knights

                for concession in senator.get_concessions():
                    if concession in GRAIN_CONCESSION_REVENUE:
                        concession_revenue = GRAIN_CONCESSION_REVENUE[concession]
                    elif concession in [Concession.HARBOR_FEES, Concession.MINING]:
                        concession_revenue = 3
                    elif concession == Concession.LAND_COMMISSIONER:
                        concession_revenue = 3
                    elif concession in [
                        Concession.LATIUM_TAX_FARMER,
                        Concession.ETRURIA_TAX_FARMER,
                        Concession.SAMNIUM_TAX_FARMER,
                        Concession.CAMPANIA_TAX_FARMER,
                        Concession.APULIA_TAX_FARMER,
                        Concession.LUCANIA_TAX_FARMER,
                    ]:
                        concession_revenue = 2
                    else:
                        concession_revenue = 0
                    senator.talents += concession_revenue
                    revenue += concession_revenue
                    # Reveal corrupt bar only for concessions that earned revenue
                    # Armaments/Ship Building reveal their bar only when forces are raised
                    if concession_revenue > 0:
                        senator.add_corrupt_concession(concession)

            Senator.objects.bulk_update(senators, ["talents", "corrupt_concessions"])
            Log.create_object(
                game_id=game.id,
                text=f"Senators in {faction.display_name} earned {revenue}T of revenue.",
            )

        # Rebel forces are maintained by the rebel, not the State (§1.06.2)
        pay_rebel_maintenance(game_id, game)
        return EffectResult()
