from typing import Callable

import pytest
from rorapp.actions.give_speech import GiveSpeechAction
from rorapp.classes.random_resolver import FakeRandomResolver
from rorapp.effects.meta.effect_executor import execute_effects_and_manage_actions
from rorapp.helpers.force_strength import force_strength
from rorapp.helpers.kill_senator import kill_senator
from rorapp.models import Campaign, Faction, Game, Legion, Log, Senator, War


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


def _setup_bankruptcy(army: Campaign) -> Game:
    game = Game.objects.get(id=army.game_id)
    game.phase = Game.Phase.MORTALITY
    game.sub_phase = Game.SubPhase.START
    game.state_treasury = -1
    game.save()
    return game


def _setup_people_revolt(army: Campaign, resolver: FakeRandomResolver) -> Faction:
    game = Game.objects.get(id=army.game_id)
    game.phase = Game.Phase.POPULATION
    game.sub_phase = Game.SubPhase.STATE_OF_REPUBLIC_SPEECH
    game.unrest = 5
    game.save()
    hrao = Senator.objects.get(game=game, family_name="Fulvius")
    hrao.add_title(Senator.Title.HRAO)
    hrao.save()
    resolver.dice_rolls = [3]
    assert hrao.faction is not None
    return hrao.faction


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
    assert not Legion.objects.filter(game=game, number=5).exists()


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
def test_an_unopposed_rebel_must_reduce_four_other_active_wars(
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
    game.refresh_from_db()
    assert game.finished_on is None
    assert game.sub_phase == Game.SubPhase.REBEL_END_GAME
    assert Log.objects.filter(
        game=game,
        text="Cornelius' march on Rome went unopposed, but he must reduce the 4 "
        "ongoing wars to 3 to win the game.",
    ).exists()


@pytest.mark.django_db
def test_rebel_wins_when_the_state_goes_bankrupt(
    revolt_battle: Callable[..., Campaign], resolver: FakeRandomResolver
):
    # Arrange
    army = revolt_battle(rebel_legions=[1, 2, 3, 4], senate_legions=[5])
    game = _setup_bankruptcy(army)
    _add_wars(game, 3)

    # Act
    execute_effects_and_manage_actions(game.id, resolver)

    # Assert
    game.refresh_from_db()
    assert game.finished_on is not None
    assert Log.objects.filter(
        game=game,
        text="Game over! The State Treasury fell into bankruptcy. With no means to "
        "sustain her obligations, the Republic fell to Cornelius, so Faction 1 wins.",
    ).exists()


@pytest.mark.django_db
def test_after_bankruptcy_the_rebel_must_reduce_four_other_active_wars(
    revolt_battle: Callable[..., Campaign], resolver: FakeRandomResolver
):
    # Arrange
    army = revolt_battle(rebel_legions=[1, 2, 3, 4], senate_legions=[5])
    game = _setup_bankruptcy(army)
    _add_wars(game, 4)

    # Act
    execute_effects_and_manage_actions(game.id, resolver)

    # Assert
    game.refresh_from_db()
    assert game.finished_on is None
    assert game.phase == Game.Phase.COMBAT
    assert game.sub_phase == Game.SubPhase.REBEL_END_GAME
    assert Log.objects.filter(
        game=game,
        text="The State Treasury fell into bankruptcy. With no means to sustain her "
        "obligations, the Republic fell to Cornelius, but he must reduce the 4 "
        "ongoing wars to 3 to win the game.",
    ).exists()


@pytest.mark.django_db
def test_bankruptcy_after_a_failed_revolt_ends_the_game_in_defeat_for_all(
    revolt_battle: Callable[..., Campaign], resolver: FakeRandomResolver
):
    # Arrange
    army = revolt_battle(rebel_legions=[1, 2, 3, 4], senate_legions=[5])
    rebel = Senator.objects.get(game=army.game_id, family_name="Cornelius")
    rebel.add_title(Senator.Title.FACTION_LEADER)
    rebel.save()
    kill_senator(rebel)
    game = _setup_bankruptcy(army)

    # Act
    execute_effects_and_manage_actions(game.id, resolver)

    # Assert
    game.refresh_from_db()
    assert game.finished_on is not None
    assert Log.objects.filter(
        game=game,
        text="Game over! The State Treasury fell into bankruptcy. With no means to "
        "sustain her obligations, the Republic collapsed.",
    ).exists()


@pytest.mark.django_db
def test_rebel_wins_when_the_people_revolt(
    revolt_battle: Callable[..., Campaign], resolver: FakeRandomResolver
):
    # Arrange
    army = revolt_battle(rebel_legions=[1, 2, 3, 4], senate_legions=[5])
    faction = _setup_people_revolt(army, resolver)

    # Act
    GiveSpeechAction().execute(faction.game_id, faction.id, {}, resolver)

    # Assert
    game = Game.objects.get(id=faction.game_id)
    assert game.finished_on is not None
    assert Log.objects.filter(
        game=game,
        text="Game over! Fulvius gave a disastrous State of the Republic speech. The "
        "people revolted, overthrowing the senatorial government, and Cornelius "
        "seized power, so Faction 1 wins.",
    ).exists()


@pytest.mark.django_db
def test_after_a_people_revolt_the_rebel_must_reduce_four_other_active_wars(
    revolt_battle: Callable[..., Campaign], resolver: FakeRandomResolver
):
    # Arrange
    army = revolt_battle(rebel_legions=[1, 2, 3, 4], senate_legions=[5])
    faction = _setup_people_revolt(army, resolver)
    _add_wars(army.game, 4)

    # Act
    GiveSpeechAction().execute(faction.game_id, faction.id, {}, resolver)

    # Assert
    game = Game.objects.get(id=faction.game_id)
    assert game.finished_on is None
    assert game.phase == Game.Phase.COMBAT
    assert game.sub_phase == Game.SubPhase.REBEL_END_GAME
    assert Log.objects.filter(
        game=game,
        text="Fulvius gave a disastrous State of the Republic speech. The people "
        "revolted, overthrowing the senatorial government, and Cornelius seized "
        "power, but he must reduce the 4 ongoing wars to 3 to win the game.",
    ).exists()
