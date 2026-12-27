from typing import List

from django.db.models import QuerySet
from django.utils.timezone import now

from rorapp.classes.random_resolver import RandomResolver
from rorapp.game_state.game_state_live import GameStateLive
from rorapp.game_state.game_state_snapshot import GameStateSnapshot
from rorapp.helpers.consul_for_life import get_consul_for_life
from rorapp.helpers.hrao import set_hrao
from rorapp.helpers.lay_down_command import lay_down_command
from rorapp.helpers.resolve_combat import resolve_combat
from rorapp.helpers.text import possessive
from rorapp.helpers.unit_lists import unit_list_to_string
from rorapp.models import Campaign, Faction, Fleet, Game, Legion, Log, Senator, War


def other_active_wars(game_id: int) -> QuerySet[War]:
    return War.objects.filter(
        game=game_id, status=War.Status.ACTIVE, primary_rebel__isnull=True
    )


def attackable_wars(game_state: GameStateLive | GameStateSnapshot) -> List[War]:
    army = next((c for c in game_state.campaigns if c.rebel_army), None)
    if not army or not any(l.campaign_id == army.id for l in game_state.legions):
        return []
    fleet_count = sum(f.campaign_id == army.id for f in game_state.fleets)
    return sorted(
        (
            w
            for w in game_state.wars
            if w.status == War.Status.ACTIVE
            and not w.primary_rebel_id
            and w.has_required_fleets(fleet_count)
        ),
        key=lambda w: w.id,
    )


def start_rebel_end_game(game: Game, rebel: Senator, coup: bool) -> None:
    for campaign in (
        Campaign.objects.filter(game=game).exclude(commander=rebel).order_by("id")
    ):
        lay_down_command(campaign)
    set_hrao(game.id)

    army = Campaign.objects.get(game=game, commander=rebel)
    Legion.objects.filter(game=game).update(campaign=army, released_by_rebel=False)
    Fleet.objects.filter(game=game).update(campaign=army)
    units = unit_list_to_string(
        list(army.legions.order_by("number")), list(army.fleets.order_by("number"))
    )
    if units:
        Log.create_object(game.id, f"{rebel.display_name} took command of {units}.")

    Faction.objects.filter(game=game).update(status_items=[])
    game.phase = Game.Phase.COMBAT
    game.sub_phase = Game.SubPhase.REBEL_END_GAME
    game.rebel_defeated_senate = False
    game.coup_succeeded = coup
    game.save()
    if not attackable_wars(GameStateSnapshot(game.id)):
        _lose_to_ongoing_wars(game, rebel.display_name)


def attack_war(
    game_id: int, rebel: Senator, war: War, random_resolver: RandomResolver
) -> None:
    faction = rebel.faction
    assert faction is not None
    rebel_name = rebel.display_name
    army = Campaign.objects.get(game=game_id, commander=rebel)
    army.war = war
    army.save()
    Senator.objects.filter(id__in=[rebel.id, army.master_of_horse_id]).update(
        location=war.location
    )
    Log.create_object(game_id, f"{rebel_name} led his army against the {war.name}.")

    naval_battle = war.naval_strength > 0
    resolve_combat(game_id, army.id, random_resolver)

    war.refresh_from_db()
    victory = (
        war.naval_strength == 0
        if naval_battle
        else war.status == War.Status.DEFEATED
    )
    survivor = Senator.objects.filter(id=rebel.id, rebel=True).first()
    if survivor:
        survivor.remove_status_item(Senator.StatusItem.CONSIDERING_LAND_BATTLE)
        survivor.save()

    game = Game.objects.get(id=game_id)
    if victory and other_active_wars(game_id).count() < 4:
        if survivor or not game.coup_succeeded:
            _finish(
                game,
                f"{possessive(rebel_name)} victories left only 3 ongoing wars, so "
                f"{faction.display_name} wins.",
            )
        else:
            _succeed_dead_rebel(game, rebel_name)
    elif (
        not victory
        or not survivor
        or not attackable_wars(GameStateSnapshot(game_id))
    ):
        _lose_to_ongoing_wars(game, rebel_name)


def _succeed_dead_rebel(game: Game, rebel_name: str) -> None:
    consul_for_life = get_consul_for_life(
        Senator.objects.filter(game=game, alive=True).select_related("faction")
    )
    if consul_for_life and consul_for_life.faction:
        _finish(
            game,
            f"{consul_for_life.display_name} ruled on as Consul for Life after the "
            f"death of {rebel_name}, so {consul_for_life.faction.display_name} wins.",
        )
        return
    game.sub_phase = Game.SubPhase.END
    game.coup_succeeded = False
    game.save()


def _lose_to_ongoing_wars(game: Game, rebel_name: str) -> None:
    active_wars = other_active_wars(game.id).count()
    _finish(
        game,
        f"With {active_wars} wars still ongoing, {rebel_name} could not hold Rome "
        "and the Republic collapsed.",
    )


def _finish(game: Game, outcome: str) -> None:
    game.finished_on = now()
    game.save()
    Log.create_object(game.id, f"Game over! {outcome}")
