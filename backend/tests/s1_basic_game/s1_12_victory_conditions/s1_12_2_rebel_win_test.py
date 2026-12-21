from typing import Callable

import pytest
from rorapp.classes.random_resolver import FakeRandomResolver
from rorapp.effects.meta.effect_executor import execute_effects_and_manage_actions
from rorapp.helpers.force_strength import force_strength
from rorapp.models import Campaign, Game, Legion, Log, Senator, War


def _setup_combat(army: Campaign) -> Game:
    game = Game.objects.get(id=army.game_id)
    game.sub_phase = Game.SubPhase.START
    game.save()
    return game


def _queue_battle(
    army: Campaign, resolver: FakeRandomResolver, modified_result: int
) -> None:
    assert army.war is not None and army.commander is not None
    senate_strength = force_strength(army.legions.count(), army.commander.military)
    resolver.dice_rolls = [modified_result - senate_strength + army.war.land_strength]


def _add_wars(game: Game, count: int) -> None:
    for index in range(count):
        War.objects.create(
            game=game,
            name=f"War {index}",
            index=0,
            land_strength=10,
            fleet_support=0,
            naval_strength=0,
            spoils=10,
            location="Sicilia",
            status=War.Status.ACTIVE,
        )


@pytest.mark.django_db
def test_rebel_who_survives_a_senate_defeat_wins(
    revolt_battle: Callable[..., Campaign], resolver: FakeRandomResolver
):
    # Arrange
    army = revolt_battle(rebel_legions=[1, 2, 3, 4], senate_legions=[5, 6])
    _queue_battle(army, resolver, 6)
    game = _setup_combat(army)

    # Act
    execute_effects_and_manage_actions(game.id, resolver)

    # Assert
    game.refresh_from_db()
    assert game.finished_on is not None
    assert Log.objects.filter(
        game=game, text="Game over! Cornelius' coup succeeded, so Faction 1 wins."
    ).exists()


@pytest.mark.django_db
def test_rebel_killed_in_a_senate_defeat_does_not_win(
    revolt_battle: Callable[..., Campaign], resolver: FakeRandomResolver
):
    # Arrange
    army = revolt_battle(rebel_legions=[1, 2, 3, 4], senate_legions=[5, 6])
    rebel = Senator.objects.get(game=army.game_id, family_name="Cornelius")
    resolver.mortality_chits = [[rebel.code]]
    _queue_battle(army, resolver, 6)
    game = _setup_combat(army)

    # Act
    execute_effects_and_manage_actions(game.id, resolver)

    # Assert
    game.refresh_from_db()
    assert game.finished_on is None


@pytest.mark.django_db
def test_senate_defeat_ends_the_game_before_the_remaining_battles(
    revolt_battle: Callable[..., Campaign], resolver: FakeRandomResolver
):
    # Arrange
    army = revolt_battle(rebel_legions=[1, 2, 3, 4], senate_legions=[5, 6])
    _queue_battle(army, resolver, 6)
    game = _setup_combat(army)
    _add_wars(game, 1)
    war = War.objects.get(game=game, name="War 0")
    commander = Senator.objects.get(game=game, family_name="Fabius")
    campaign = Campaign.objects.create(game=game, war=war, commander=commander)
    Legion.objects.create(game=game, number=9, campaign=campaign)

    # Act
    execute_effects_and_manage_actions(game.id, resolver)

    # Assert
    war.refresh_from_db()
    assert not war.fought_land_battle


@pytest.mark.django_db
def test_rebel_wins_when_the_senate_does_not_attack_him(
    revolt_battle: Callable[..., Campaign], resolver: FakeRandomResolver
):
    # Arrange
    army = revolt_battle(rebel_legions=[1, 2, 3, 4], senate_legions=[5])
    game = _setup_combat(army)
    army.delete()

    # Act
    execute_effects_and_manage_actions(game.id, resolver)

    # Assert
    game.refresh_from_db()
    assert game.finished_on is not None
    assert Log.objects.filter(
        game=game,
        text="Game over! Cornelius' march on Rome went unopposed, so Faction 1 wins.",
    ).exists()


@pytest.mark.django_db
def test_rebel_does_not_win_when_a_stalemate_destroys_the_senate_army(
    revolt_battle: Callable[..., Campaign], resolver: FakeRandomResolver
):
    # Arrange
    army = revolt_battle(rebel_legions=[1, 2, 3, 4], senate_legions=[5])
    _queue_battle(army, resolver, 12)
    game = _setup_combat(army)

    # Act
    execute_effects_and_manage_actions(game.id, resolver)

    # Assert
    game.refresh_from_db()
    assert game.finished_on is None
    assert not Legion.objects.filter(game=game, number=5, destroyed=False).exists()


@pytest.mark.django_db
def test_revolt_stops_counting_toward_four_active_wars_once_the_rebel_wins(
    revolt_battle: Callable[..., Campaign], resolver: FakeRandomResolver
):
    # Arrange
    army = revolt_battle(rebel_legions=[1, 2, 3, 4], senate_legions=[5])
    game = _setup_combat(army)
    army.delete()
    _add_wars(game, 3)

    # Act
    execute_effects_and_manage_actions(game.id, resolver)

    # Assert
    assert Log.objects.filter(
        game=game,
        text="Game over! Cornelius' march on Rome went unopposed, so Faction 1 wins.",
    ).exists()


@pytest.mark.django_db
def test_four_other_active_wars_end_the_game_in_defeat_for_all(
    revolt_battle: Callable[..., Campaign], resolver: FakeRandomResolver
):
    # Arrange
    army = revolt_battle(rebel_legions=[1, 2, 3, 4], senate_legions=[5])
    game = _setup_combat(army)
    army.delete()
    _add_wars(game, 4)

    # Act
    execute_effects_and_manage_actions(game.id, resolver)

    # Assert
    assert Log.objects.filter(
        game=game,
        text="Game over! Cornelius' march on Rome went unopposed, but with 4 "
        "ongoing wars the Republic collapsed soon after.",
    ).exists()
