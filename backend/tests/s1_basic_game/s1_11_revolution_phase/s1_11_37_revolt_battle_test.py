from typing import Callable

import pytest
from rorapp.classes.faction_status_item import FactionStatusItem
from rorapp.classes.random_resolver import FakeRandomResolver
from rorapp.engine import tick
from rorapp.helpers.hot.campaign_properties import is_land_victory
from rorapp.helpers.hot.force_strength import force_strength
from rorapp.models import Campaign, Faction, Game, Legion, Log, Senator, War


def _roll_for(army: Campaign, modified_result: int) -> int:
    """The 3d6 roll that gives this army the modified result wanted."""

    assert army.war is not None and army.commander is not None
    senate_strength = force_strength(
        sum(l.strength for l in army.legions.filter(destroyed=False)), army.commander.military
    )
    return modified_result - senate_strength + army.war.land_strength


def _fight(army: Campaign, resolver: FakeRandomResolver, modified_result: int):
    resolver.dice_rolls = [_roll_for(army, modified_result)]
    game = Game.objects.get(id=army.game_id)
    game.sub_phase = Game.SubPhase.START
    game.save()
    tick(game.id, resolver)


def _fight_multi(army: Campaign, resolver: FakeRandomResolver, modified_result: int):
    """Like _fight, but sets up multi-army resolution via preferred attacker."""
    assert army.commander is not None
    army.commander.add_status_item(Senator.StatusItem.PREFERRED_ATTACKER)
    army.commander.save()
    for faction in Faction.objects.filter(game=army.game_id):
        faction.add_status_item(FactionStatusItem.DONE)
        faction.save()
    _fight(army, resolver, modified_result)


def _rebel(army: Campaign) -> Senator:
    return Senator.objects.get(game=army.game_id, family_name="Cornelius")


@pytest.mark.django_db
def test_losses_are_applied_to_both_armies(
    revolt_battle: Callable[..., Campaign], resolver: FakeRandomResolver
):
    # Arrange
    army = revolt_battle(rebel_legions=[1, 2, 3, 4], senate_legions=[5, 6, 7, 8])

    # Act
    _fight(army, resolver, 12)

    # Assert
    assert Legion.objects.filter(campaign=army, destroyed=False).count() == 3
    assert Legion.objects.filter(campaign__commander__rebel=True, destroyed=False).count() == 3
    assert Log.objects.filter(
        game=army.game_id, text__contains="The Rebels lost 1 Legion (I)."
    ).exists()


@pytest.mark.django_db
def test_stalemate_leaves_the_revolt_standing_at_its_new_strength(
    revolt_battle: Callable[..., Campaign], resolver: FakeRandomResolver
):
    # Arrange
    army = revolt_battle(rebel_legions=[1, 2, 3, 4], senate_legions=[5, 6, 7, 8])
    rebel = _rebel(army)

    # Act
    _fight(army, resolver, 12)

    # Assert
    revolt = War.objects.get(game=army.game_id, primary_rebel=rebel)
    assert revolt.status == War.Status.ACTIVE
    survivors = Legion.objects.filter(campaign__commander=rebel, destroyed=False)
    assert survivors.count() == 3
    assert revolt.land_strength == force_strength(
        sum(l.strength for l in survivors), rebel.military
    )
    assert Game.objects.get(id=army.game_id).unrest == 3


@pytest.mark.django_db
def test_stalemate_hardens_a_legion_on_each_side(
    revolt_battle: Callable[..., Campaign], resolver: FakeRandomResolver
):
    # Arrange
    army = revolt_battle(rebel_legions=[1, 2, 3, 4], senate_legions=[5, 6, 7, 8])
    rebel = _rebel(army)

    # Act
    _fight(army, resolver, 12)

    # Assert
    assert Legion.objects.get(game=army.game_id, number=2).allegiance == rebel
    assert Legion.objects.get(game=army.game_id, number=6).allegiance == army.commander


@pytest.mark.django_db
def test_senate_victory_kills_the_rebel_and_ends_the_revolt(
    revolt_battle: Callable[..., Campaign], resolver: FakeRandomResolver
):
    # Arrange
    army = revolt_battle(rebel_legions=[1, 2], senate_legions=[5, 6, 7, 8])
    rebel = _rebel(army)

    # Act
    _fight(army, resolver, 18)

    # Assert
    rebel.refresh_from_db()
    assert not rebel.rebel
    revolt = War.objects.get(game=army.game_id, name="Revolt")
    assert revolt.status == War.Status.DEFEATED
    assert Legion.objects.filter(game=army.game_id, number__in=[1, 2], destroyed=False).filter(
        campaign__isnull=True
    ).count() == 2
    assert Game.objects.get(id=army.game_id).unrest == 2


@pytest.mark.django_db
def test_senate_victor_keeps_his_command_until_the_revolution_phase(
    revolt_battle: Callable[..., Campaign], resolver: FakeRandomResolver
):
    # Arrange
    army = revolt_battle(rebel_legions=[1, 2], senate_legions=[5, 6, 7, 8])

    # Act
    _fight(army, resolver, 18)

    # Assert
    army.refresh_from_db()
    assert is_land_victory(army)


@pytest.mark.django_db
def test_senate_victory_rewards_half_the_rebel_strength(
    revolt_battle: Callable[..., Campaign], resolver: FakeRandomResolver
):
    # Arrange
    army = revolt_battle(rebel_legions=[1, 2, 3], senate_legions=[5, 6, 7, 8])
    assert army.war is not None and army.commander is not None
    influence = army.commander.influence
    glory = (army.war.land_strength + 1) // 2

    # Act
    _fight(army, resolver, 18)

    # Assert
    army.commander.refresh_from_db()
    assert army.commander.influence == influence + glory


@pytest.mark.django_db
def test_senate_victory_sends_the_other_senate_armies_home(
    revolt_battle: Callable[..., Campaign], resolver: FakeRandomResolver
):
    # Arrange
    army = revolt_battle(
        rebel_legions=[1, 2], senate_legions=[5, 6, 7, 8], other_senate_legions=[9]
    )
    other_commander = Senator.objects.get(game=army.game_id, family_name="Fabius")

    # Act
    _fight_multi(army, resolver, 18)

    # Assert
    other_commander.refresh_from_db()
    assert other_commander.location == "Rome"
    assert Legion.objects.get(game=army.game_id, number=9).campaign is None


@pytest.mark.django_db
def test_senate_defeat_leaves_the_rebel_army_whole(
    revolt_battle: Callable[..., Campaign], resolver: FakeRandomResolver
):
    # Arrange
    army = revolt_battle(rebel_legions=[1, 2, 3, 4], senate_legions=[5, 6])

    # Act
    _fight(army, resolver, 6)

    # Assert
    assert Legion.objects.filter(campaign__commander__rebel=True, destroyed=False).count() == 4
    assert Game.objects.get(id=army.game_id).unrest == 3


@pytest.mark.django_db
def test_senate_defeat_sends_every_senate_army_to_the_reserve(
    revolt_battle: Callable[..., Campaign], resolver: FakeRandomResolver
):
    # Arrange
    army = revolt_battle(
        rebel_legions=[1, 2, 3, 4], senate_legions=[5, 6, 7], other_senate_legions=[9]
    )
    other_commander = Senator.objects.get(game=army.game_id, family_name="Fabius")

    # Act
    _fight_multi(army, resolver, 6)

    # Assert
    other_commander.refresh_from_db()
    assert other_commander.location == "Rome"
    assert Legion.objects.filter(
        game=army.game_id, number__in=[5, 6, 7, 9], campaign__isnull=False, destroyed=False
    ).count() == 0


@pytest.mark.django_db
def test_senate_defeat_hardens_a_rebel_legion(
    revolt_battle: Callable[..., Campaign], resolver: FakeRandomResolver
):
    # Arrange
    army = revolt_battle(rebel_legions=[1, 2, 3, 4], senate_legions=[5, 6])

    # Act
    _fight(army, resolver, 6)

    # Assert
    assert Legion.objects.get(game=army.game_id, number=1).allegiance == _rebel(army)


@pytest.mark.django_db
def test_a_mortality_chit_can_kill_the_rebel(
    revolt_battle: Callable[..., Campaign], resolver: FakeRandomResolver
):
    # Arrange
    army = revolt_battle(rebel_legions=[1, 2, 3, 4], senate_legions=[5, 6, 7, 8])
    rebel = _rebel(army)
    resolver.mortality_chits = [[rebel.code]]

    # Act
    _fight(army, resolver, 12)

    # Assert
    rebel.refresh_from_db()
    assert not rebel.rebel
    assert War.objects.get(game=army.game_id, name="Revolt").status == (
        War.Status.DEFEATED
    )
    assert army.commander is not None
    army.commander.refresh_from_db()
    assert army.commander.location == "Rome"


@pytest.mark.django_db
def test_rebel_who_loses_his_army_is_killed_and_the_revolt_fails(
    revolt_battle: Callable[..., Campaign], resolver: FakeRandomResolver
):
    # Arrange
    army = revolt_battle(rebel_legions=[1], senate_legions=[5, 6, 7, 8])
    rebel = _rebel(army)

    # Act
    _fight(army, resolver, 12)

    # Assert
    rebel.refresh_from_db()
    assert not rebel.rebel
    assert rebel.location == "Rome"
    assert War.objects.get(game=army.game_id, name="Revolt").status == (
        War.Status.DEFEATED
    )
    assert Log.objects.filter(
        game=army.game_id, text="Cornelius lost the last of his army."
    ).exists()
    assert Log.objects.filter(
        game=army.game_id, text="The revolt ended with the death of Cornelius."
    ).exists()
    assert Log.objects.filter(
        game=army.game_id, text__contains="bringing an end to the Revolt."
    ).exists()

@pytest.mark.django_db
def test_the_revolt_can_capture_the_senate_commander(
    revolt_battle: Callable[..., Campaign], resolver: FakeRandomResolver
):
    # Arrange
    army = revolt_battle(rebel_legions=[1, 2, 3, 4], senate_legions=[5, 6, 7, 8])
    assert army.commander is not None
    resolver.mortality_chits = [["99", army.commander.code]]

    # Act
    _fight(army, resolver, 11)

    # Assert
    army.commander.refresh_from_db()
    assert army.commander.alive
    assert army.commander.captor == War.objects.get(game=army.game_id, name="Revolt")


@pytest.mark.django_db
def test_a_captive_of_the_revolt_is_killed_when_it_fails(
    revolt_battle: Callable[..., Campaign], resolver: FakeRandomResolver
):
    # Arrange
    army = revolt_battle(rebel_legions=[1, 2, 3, 4], senate_legions=[5, 6, 7, 8])
    assert army.commander is not None
    resolver.mortality_chits = [[_rebel(army).code, army.commander.code]]

    # Act
    _fight(army, resolver, 11)

    # Assert
    assert Log.objects.filter(
        game=army.game_id, text__contains="was killed in captivity."
    ).exists()
