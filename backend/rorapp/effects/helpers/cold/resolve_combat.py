import math
from typing import List
from rorapp.classes.game_effect_item import GameEffect
from rorapp.classes.random_resolver import RandomResolver
from rorapp.effects.helpers.hot.combat_results import combat_losses, combat_result
from rorapp.helpers.cold.enemy_leaders import get_matching_enemy_leaders
from rorapp.effects.helpers.cold.enemy_leaders import get_matching_wars
from rorapp.helpers.hot.force_strength import force_strength
from rorapp.helpers.hot.game_data import get_senator_codes, load_statesmen
from rorapp.helpers.cold.hrao import set_hrao
from rorapp.helpers.cold.kill_senator import (
    CauseOfDeath,
    kill_secondary_rebels,
    kill_senator,
    kill_senators,
    leave_campaigns,
)
from rorapp.helpers.cold.lay_down_command import lay_down_command
from rorapp.helpers.hot.text import format_list
from rorapp.helpers.cold.unit_lists import unit_list_to_string
from rorapp.helpers.cold.provinces import award_provinces_for_war
from rorapp.helpers.cold.revolt_strength import update_revolt_strength
from rorapp.models import Campaign, Game, Log, Senator
from rorapp.models.fleet import Fleet
from rorapp.models.legion import Legion
from rorapp.models.war import War


def _get_matching_war_multiplier(war: War) -> int:
    """Return the strength multiplier from active matching wars (1, 2, 3, or 4)."""
    if not war.series_name:
        return 1
    return max(
        1,
        War.objects.filter(
            game=war.game_id,
            series_name=war.series_name,
            status=War.Status.ACTIVE,
        ).count(),
    )


def _get_desertion_strength(level: int, dice: List[int], on_even: bool) -> int:
    """Return the strength a desertion shifts the war by, if the roll deserts (1.07.21)."""
    if level == 0 or (sum(dice) % 2 == 0) != on_even:
        return 0

    # The light blue side uses the black die, the dark blue side the white dice
    return dice[0] if level == 1 else sum(dice[1:])


def _promote_veteran(
    game_id: int,
    legions: List[Legion],
    commander: Senator | None,
    random_resolver: RandomResolver,
) -> None:
    promoted_legion = random_resolver.select_veteran(
        [l for l in legions if not l.veteran]
    )
    if not promoted_legion:
        return
    promoted_legion.veteran = True
    # A dead commander has no card on which to place the allegiance marker
    if commander:
        promoted_legion.allegiance = commander
    promoted_legion.save()
    veteran_log_text = f"Legion {promoted_legion.name} hardened into a Veteran Legion"
    if commander:
        veteran_log_text += f", owing allegiance to {commander.display_name}."
    else:
        veteran_log_text += "."
    Log.create_object(game_id=game_id, text=veteran_log_text)


def resolve_combat(
    game_id: int, campaign_id: int, random_resolver: RandomResolver
) -> bool:

    campaign = Campaign.objects.get(game=game_id, id=campaign_id)
    if not campaign:
        return False
    campaign.pending = False
    campaign.imminent = False
    campaign.save()

    war = campaign.war
    commander = campaign.commander
    master_of_horse = campaign.master_of_horse
    if not war or not commander:
        return False

    # Determine dice roll and modifier
    dice = random_resolver.roll_dice_values(3)
    unmodified_result = sum(dice)
    naval_battle = war.naval_strength > 0
    active_leaders = list(get_matching_enemy_leaders(game_id, war, active=True))
    leader_strength = sum(l.strength for l in active_leaders)
    matching_war_multiplier = _get_matching_war_multiplier(war)

    combined_military = commander.military + (
        master_of_horse.military if master_of_horse else 0
    )
    if naval_battle:
        naval_force = len(campaign.fleets.filter(destroyed=False))
        positive_modifier = force_strength(naval_force, combined_military)
        negative_modifier = (
            war.naval_strength * matching_war_multiplier + leader_strength
        )
        war.fought_naval_battle = True
    else:
        land_force = sum(l.strength for l in campaign.legions.filter(destroyed=False))
        positive_modifier = force_strength(land_force, combined_military)
        negative_modifier = (
            war.land_strength * matching_war_multiplier + leader_strength
        )
        war.fought_land_battle = True
    game = Game.objects.get(id=game_id)
    allied_level = game.count_effect(GameEffect.ALLIED_DESERTION)
    allied_desertion = _get_desertion_strength(allied_level, dice, on_even=True)
    if allied_desertion:
        negative_modifier += allied_desertion
        deserters = "wavering allies" if allied_level == 1 else "shaken troops"
        Log.create_object(
            game_id,
            f"Rome's {deserters} deserted, strengthening the {war.name} by {allied_desertion}.",
        )

    enemy_level = game.count_effect(GameEffect.ENEMY_DESERTION)
    enemy_desertion = _get_desertion_strength(enemy_level, dice, on_even=False)
    # A war's strength cannot be lowered below 0 (1.07.21)
    applied_enemy_desertion = min(enemy_desertion, negative_modifier)
    if applied_enemy_desertion:
        negative_modifier -= applied_enemy_desertion
        deserters = "Enemy allies" if enemy_level == 1 else "Enemy mercenaries"
        Log.create_object(
            game_id,
            f"{deserters} deserted, weakening the {war.name} by {applied_enemy_desertion}.",
        )
    evil_omens_level = game.count_effect(GameEffect.EVIL_OMENS)
    modifier = positive_modifier - negative_modifier - evil_omens_level
    modified_result = unmodified_result + modifier

    # Check if the commander is a statesman who nullifies disaster/standoff for this war's series
    commander_data = None
    if commander.statesman_name:
        statesmen_dict = load_statesmen()
        commander_data = next(
            (v for v in statesmen_dict.values() if v["code"] == commander.code), None
        )
    nullified = (
        commander_data is not None
        and bool(war.series_name)
        and war.series_name in commander_data.get("nullifies_series", [])
    )
    roll_would_be_disaster = war.is_active_disaster(unmodified_result)
    roll_would_be_standoff = war.is_active_standoff(unmodified_result)

    # Determine result
    result = None
    if not nullified and war.is_active_disaster(unmodified_result):
        result = "disaster"
        war.spend_disaster(unmodified_result)
    elif not nullified and war.is_active_standoff(unmodified_result):
        result = "standoff"
        war.spend_standoff(unmodified_result)
    else:
        for leader in active_leaders:
            if (
                unmodified_result == leader.disaster_number
                and leader.disaster_number not in war.spent_disaster_numbers
            ):
                result = "disaster"
                war.spend_disaster(leader.disaster_number)
                Log.create_object(
                    game_id,
                    f"{leader.name}'s tactical skill caused an automatic disaster.",
                )
                break
            elif (
                unmodified_result == leader.standoff_number
                and leader.standoff_number not in war.spent_standoff_numbers
            ):
                result = "standoff"
                war.spend_standoff(leader.standoff_number)
                Log.create_object(
                    game_id,
                    f"{leader.name}'s tactical skill caused an automatic standoff.",
                )
                break

    if result is None:
        result = combat_result(modified_result)

    war.save()

    if nullified and (roll_would_be_disaster or roll_would_be_standoff):
        outcome = "disaster" if roll_would_be_disaster else "standoff"
        Log.create_object(
            game_id=game_id,
            text=f"A statesman's ability prevented a {outcome}.",
        )

    # Determine losses
    fleets = list(campaign.fleets.filter(destroyed=False))
    legions = list(campaign.legions.filter(destroyed=False))
    # Fleets play no role in a revolt (1.11.3)
    fleet_losses = (
        0
        if war.primary_rebel_id
        else combat_losses(result, modified_result, len(fleets))
    )
    legion_losses = combat_losses(result, modified_result, len(legions))

    original_fleet_losses = fleet_losses
    original_legion_losses = legion_losses
    if commander_data and "halves_losses" in commander_data.get("special", []):
        fleet_losses = math.ceil(fleet_losses / 2)
        legion_losses = math.ceil(legion_losses / 2)
    fabius_saved_fleets = original_fleet_losses - fleet_losses
    fabius_saved_legions = original_legion_losses - legion_losses

    destroyed_fleets: List[Fleet]
    surviving_fleets: List[Fleet]
    destroyed_fleets, surviving_fleets = random_resolver.select_casualties(
        fleets, fleet_losses
    )
    fleet_survivals = len(surviving_fleets)

    destroyed_legions: List[Legion]
    surviving_legions: List[Legion]
    destroyed_legions, surviving_legions = random_resolver.select_casualties(
        legions, legion_losses
    )
    legion_survivals = len(surviving_legions)

    # The Rebel Army takes the same losses, except in a Senate Defeat (1.11.37)
    rebel = war.primary_rebel
    rebel_campaign = (
        Campaign.objects.filter(war=war, commander=rebel, dissolved=False).first() if rebel else None
    )
    rebel_legions = list(rebel_campaign.legions.filter(destroyed=False)) if rebel_campaign else []
    destroyed_rebel_legions: List[Legion] = []
    surviving_rebel_legions = rebel_legions
    if rebel and result != "defeat":
        destroyed_rebel_legions, surviving_rebel_legions = (
            random_resolver.select_casualties(
                rebel_legions,
                combat_losses(result, modified_result, len(rebel_legions)),
            )
        )
    # A rebel whose army is destroyed is defeated and killed (1.11.371)
    revolt_crushed = bool(rebel and not surviving_rebel_legions)

    war_ends = False
    if result == "victory" and (
        (naval_battle and war.land_strength == 0)
        or (not naval_battle and war.naval_strength == 0)
    ):
        war_ends = True

    # Start building the main notification
    log_text = "In a "
    log_text += "naval" if naval_battle else "land"
    log_text += f" battle, {commander.display_name}"
    log_text += "'" if commander.display_name.endswith("s") else "'s"
    log_text += " Campaign"
    log_text += " won" if result == "victory" else " met with"
    log_text += f" a {result}"

    if war_ends or revolt_crushed:
        log_text += f", bringing an end to the {war.name}."
    elif result == "victory":
        log_text += f", eliminating enemy naval control in the {war.name}."
    else:
        log_text += f", allowing the {war.name} to continue."
    if destroyed_legions or destroyed_fleets:
        log_text += (
            f" {unit_list_to_string(list(destroyed_legions), list(destroyed_fleets))}"
        )
    if destroyed_legions or destroyed_fleets:
        if len(destroyed_legions) + len(destroyed_fleets) > 1:
            log_text += " were"
        else:
            log_text += " was"
    else:
        log_text += " No"
        if legions:
            log_text += " legions"
            if fleets:
                log_text += " or"
        if fleets:
            log_text += " fleets"
        log_text += " were"
    log_text += " lost."
    if destroyed_rebel_legions:
        log_text += (
            f" The rebels lost {unit_list_to_string(destroyed_rebel_legions, [])}."
        )

    if fabius_saved_legions > 0 or fabius_saved_fleets > 0:
        saved_parts = []
        if fabius_saved_legions > 0:
            saved_parts.append(
                f"{fabius_saved_legions} {'legion' if fabius_saved_legions == 1 else 'legions'}"
            )
        if fabius_saved_fleets > 0:
            saved_parts.append(
                f"{fabius_saved_fleets} {'fleet' if fabius_saved_fleets == 1 else 'fleets'}"
            )
        log_text += f" Fabius' delaying tactics saved {' and '.join(saved_parts)} from destruction."

    # Update unrest, which in a revolt only a Senate Victory changes (1.11.373)
    if result in ["defeat", "disaster"] and not rebel:
        if result == "defeat":
            unrest_change = 2
        elif result == "disaster":
            unrest_change = 1
        game.unrest += unrest_change
        game.save()
        log_text += f" Unrest increased by {unrest_change}."
    elif result == "victory":
        unrest_change = game.change_unrest(-1)
        game.save()
        if unrest_change == -1:
            log_text += f" Unrest lowered by 1."

    # Spoils
    if war_ends and war.spoils:
        log_text += f" The State Treasury gained {war.spoils}T in spoils of war."
        game.state_treasury += war.spoils
        game.save()

    Log.create_object(game_id=game_id, text=log_text)

    # Apply losses
    destroyed_fleet_ids = [f.id for f in destroyed_fleets]
    if destroyed_fleet_ids:
        Fleet.objects.filter(id__in=destroyed_fleet_ids).update(destroyed=True)
    destroyed_legion_ids = [l.id for l in destroyed_legions + destroyed_rebel_legions]
    if destroyed_legion_ids:
        Legion.objects.filter(id__in=destroyed_legion_ids).update(destroyed=True)

    # Kill or capture commander
    commander_killed = master_of_horse_killed = False
    captive = None
    codes: List[str] = []
    # In a revolt, chits are drawn even in a Senate Defeat, and can kill the rebel (1.10.7)
    if result != "defeat" or rebel:
        codes = [
            str(c)
            for c in random_resolver.draw_mortality_chits(fleet_losses + legion_losses)
        ]
    if result == "defeat":
        commander_killed = master_of_horse_killed = True
    else:
        drawn = [
            s
            for s in [commander, master_of_horse]
            if s and get_senator_codes(s.code)[0] in codes
        ]
        # The last chit of two or more drawn in a battle that was not a
        # victory captures its senator instead of killing him (1.10.71)
        if len(codes) > 1 and result != "victory":
            captive = next(
                (s for s in drawn if get_senator_codes(s.code)[0] == codes[-1]), None
            )
        commander_killed = commander in drawn and commander != captive
        master_of_horse_killed = master_of_horse in drawn and master_of_horse != captive
    commander_captured = commander == captive
    rebel_killed = bool(rebel and get_senator_codes(rebel.code)[0] in codes)
    rebel_master_of_horse = rebel_campaign.master_of_horse if rebel_campaign else None
    if commander_killed:
        kill_senator(commander, CauseOfDeath.BATTLE)
    if master_of_horse and master_of_horse_killed:
        kill_senator(master_of_horse, CauseOfDeath.BATTLE)
    if (
        rebel_master_of_horse
        and get_senator_codes(rebel_master_of_horse.code)[0] in codes
    ):
        kill_senator(rebel_master_of_horse, CauseOfDeath.BATTLE)
    if captive:
        captive.captor = war
        captive.save()
        leave_campaigns(captive)
        captive_name = captive.display_name
        if captive.faction:
            captive_name += f" of {captive.faction.display_name}"
        Log.create_object(
            game_id,
            f"{captive_name} was captured and held for a ransom of {captive.ransom}T.",
        )

    # Return surviving Master of Horse to Rome
    if (
        master_of_horse
        and (commander_killed or commander_captured)
        and not (master_of_horse_killed or master_of_horse == captive)
    ):
        master_of_horse.location = "Rome"
        master_of_horse.save()
        Campaign.objects.filter(id=campaign.id).update(master_of_horse=None)
        Log.create_object(
            game_id,
            f"{master_of_horse.display_name} returned to Rome following the "
            f"{'capture' if commander_captured else 'death'} of the Dictator.",
        )

    # Update commander stats
    commander_log_text = ""
    if not commander_killed:
        glory_amount = 0
        popularity_loss = legion_losses // 2
        if result == "victory":
            glory_amount = (
                (war.naval_strength + 1) // 2
                if naval_battle
                else (war.land_strength + 1) // 2
            )
        popularity_change = commander.change_popularity(glory_amount - popularity_loss)
        if result == "victory":
            commander.influence += glory_amount
            commander_log_text += f"Military glory rewards {commander.display_name} with {glory_amount} influence"
            if popularity_change > 0:
                commander_log_text += f" and {popularity_change} popularity"
            commander_log_text += "."
        commander.save()
        if popularity_change < 0:
            if commander_log_text:
                commander_log_text += " "
            subject = "him" if commander_log_text else commander.display_name
            commander_log_text += f"Loss of legions caused {subject} to lose {-popularity_change} popularity."
        if commander_log_text:
            Log.create_object(game_id=game_id, text=commander_log_text)

    # Promote a surviving legion to veteran status
    if not naval_battle and result in ["victory", "stalemate", "standoff"]:
        _promote_veteran(
            game_id,
            surviving_legions,
            None if commander_killed else commander,
            random_resolver,
        )
    # A rebel legion hardens in a Senate Defeat or a stalemate (1.10.5)
    if rebel and result in ["defeat", "stalemate"]:
        _promote_veteran(
            game_id,
            surviving_rebel_legions,
            None if rebel_killed else rebel,
            random_resolver,
        )

    # Handle end of war
    if war_ends:
        if rebel:
            # Defeating the revolt before the kill stops his death from
            # reporting the revolt's end a second time (1.11.371)
            war.status = War.Status.DEFEATED
            war.save(update_fields=["status"])
            kill_senator(rebel, CauseOfDeath.BATTLE)
            kill_secondary_rebels(game_id)
        # no province awarded for naval-only war
        if not naval_battle:
            award_provinces_for_war(game, war)
        returning_senators = []
        returning_legions: List[Legion] = []
        returning_fleets: List[Fleet] = []

        # A Land Victory keeps the victorious Commander in the field until the
        # Revolution Phase (1.11.3), so only the other Commanders return (1.10.4)
        victor_keeps_command = not naval_battle and not commander_killed

        war_campaigns = Campaign.objects.filter(game_id=game_id, war_id=war.id, dissolved=False)
        for war_campaign in war_campaigns:
            if victor_keeps_command and war_campaign.id == campaign.id:
                continue
            returning_legions.extend(
                Legion.objects.filter(game=game, campaign=war_campaign, destroyed=False)
            )
            returning_fleets.extend(
                Fleet.objects.filter(game=game, campaign=war_campaign, destroyed=False)
            )
            if war_campaign.commander:
                # Fetch fresh commander from database to avoid stale object issues
                campaign_commander = Senator.objects.get(id=war_campaign.commander.id)
                campaign_commander.location = "Rome"
                campaign_commander.remove_title(Senator.Title.PROCONSUL)
                campaign_commander.save()
                returning_senators.append(campaign_commander)
                if war_campaign.master_of_horse:
                    campaign_moh = Senator.objects.get(
                        id=war_campaign.master_of_horse.id
                    )
                    campaign_moh.location = "Rome"
                    campaign_moh.save()
                    returning_senators.append(campaign_moh)
            Legion.objects.filter(campaign=war_campaign).update(campaign=None)
            Fleet.objects.filter(campaign=war_campaign).update(campaign=None)
            war_campaign.dissolved = True
            war_campaign.save(update_fields=["dissolved"])

        # A defeated war stays on the table so the victor's campaign can still
        # name it while he waits to lay down his command (1.11.3)
        war.status = War.Status.DEFEATED
        war.unprosecuted = False
        # A dead rebel without a family card is gone, so leave primary_rebel alone
        war.save(update_fields=["status", "unprosecuted"])

        # Captives are killed if their War is defeated (1.10.71)
        kill_senators(Senator.objects.filter(captor=war), CauseOfDeath.CAPTIVITY)

        # Deactivate enemy leaders if they have no remaining active matching war
        survived_leaders = []
        for leader in active_leaders:
            matching_wars = get_matching_wars(
                game_id, leader, statuses=[War.Status.ACTIVE]
            )
            if not matching_wars.exists():
                leader.active = False
                leader.save()
                survived_leaders.append(leader.name)
        if survived_leaders:
            Log.create_object(
                game_id,
                f"{format_list(survived_leaders)} withdrew following Rome's victory.",
            )

        return_log_text = ""
        if returning_senators:
            commander_names = [c.display_name for c in returning_senators]
            return_log_text += f"{format_list(commander_names)} returned to Rome."
            if returning_legions or returning_fleets:
                return_log_text += " "
        if returning_legions or returning_fleets:
            return_log_text += f"{unit_list_to_string(returning_legions, returning_fleets)} returned to the reserve forces."
        if return_log_text:
            Log.create_object(game_id, return_log_text)

    # Naval victory
    elif result == "victory":
        war.naval_strength = 0
        war.save()
        if not commander_killed and legion_survivals == 0:
            campaign.commander = None
            campaign.master_of_horse = None
            campaign.save()
            commander = Senator.objects.get(id=commander.id)
            commander.location = "Rome"
            commander.remove_title(Senator.Title.PROCONSUL)
            commander.save()
            returning_senators = [commander]
            if master_of_horse and not master_of_horse_killed:
                master_of_horse = Senator.objects.get(id=master_of_horse.id)
                master_of_horse.location = "Rome"
                master_of_horse.save()
                returning_senators.append(master_of_horse)

            # The force has no legions left to fight on, so the surviving
            # fleets return home with the commander
            for fleet in surviving_fleets:
                fleet.campaign = None
            Fleet.objects.bulk_update(surviving_fleets, ["campaign"])

            return_log_text = (
                f"{format_list([s.display_name for s in returning_senators])} "
                "returned to Rome because no legions were present for the "
                "land battle."
            )
            if surviving_fleets:
                return_log_text += f" {unit_list_to_string([], surviving_fleets)} returned to the reserve forces."
            Log.create_object(game_id, return_log_text)

            campaign.dissolved = True
            campaign.save(update_fields=["dissolved"])
        elif not commander_killed and legion_survivals > 0:
            if fleet_survivals >= war.fleet_support and war.land_strength > 0:
                commander.add_status_item(Senator.StatusItem.CONSIDERING_LAND_BATTLE)
                commander.save()

    # Dissolve campaign if commander killed or captured and no units survived
    if (commander_killed or commander_captured) and (
        fleet_survivals + legion_survivals
    ) == 0:
        try:
            campaign = Campaign.objects.get(game=game_id, id=campaign_id)
            campaign.dissolved = True
            campaign.save(update_fields=["dissolved"])
        except Campaign.DoesNotExist:
            pass

    if rebel and result != "victory":
        # A rebel loses popularity for his losses like any commander (1.10.61)
        popularity_change = rebel.change_popularity(-(len(destroyed_rebel_legions) // 2))
        if popularity_change < 0:
            rebel.save(update_fields=["popularity"])
            Log.create_object(
                game_id,
                f"Loss of legions caused {rebel.display_name} to lose "
                f"{-popularity_change} popularity.",
            )
        if rebel_killed:
            kill_senator(rebel, CauseOfDeath.BATTLE)
        elif revolt_crushed:
            Log.create_object(
                game_id, f"{rebel.display_name} lost the last of his army."
            )
            kill_senator(rebel, CauseOfDeath.BATTLE)
        else:
            update_revolt_strength(war)
            if result == "defeat":
                # Every surviving Senate army returns to the reserve (1.11.373)
                for senate_army in Campaign.objects.filter(war=war, dissolved=False).exclude(
                    commander=rebel
                ):
                    lay_down_command(senate_army)
                set_hrao(game_id)
                game.rebel_defeated_senate = True
                game.save(update_fields=["rebel_defeated_senate"])

    return True
