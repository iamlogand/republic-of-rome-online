from typing import Callable

import pytest
from rorapp.classes.concession import Concession
from rorapp.engine import tick
from rorapp.helpers.cold.game_properties import get_available_concessions
from rorapp.models import Campaign, Game, Log, Senator

pytestmark = pytest.mark.usefixtures("civil_war_flag")


@pytest.mark.django_db
def test_rebel_returns_his_concessions(
    land_victor: Campaign, declare_and_end_phase: Callable[[Campaign], None]
):
    # Arrange
    commander = land_victor.commander
    assert commander is not None
    commander.add_concession(Concession.MINING)
    commander.add_concession(Concession.HARBOR_FEES)
    commander.save()

    # Act
    declare_and_end_phase(land_victor)

    # Assert
    commander.refresh_from_db()
    assert commander.get_concessions() == []
    game = Game.objects.get(id=commander.game_id)
    assert Concession.MINING.value in get_available_concessions(game)
    assert Concession.HARBOR_FEES.value in get_available_concessions(game)
    assert Log.objects.filter(
        game=game,
        text="Cornelius forfeited the mining and harbor fees concessions.",
    ).exists()


@pytest.mark.django_db
def test_rebel_loses_his_knights(
    land_victor: Campaign, declare_and_end_phase: Callable[[Campaign], None]
):
    # Arrange
    commander = land_victor.commander
    assert commander is not None
    commander.knights = 3
    commander.save()

    # Act
    declare_and_end_phase(land_victor)

    # Assert
    commander.refresh_from_db()
    assert commander.knights == 0
    assert Log.objects.filter(
        game=commander.game_id, text="Cornelius forfeited his 3 knights."
    ).exists()


@pytest.mark.django_db
def test_rebel_earns_no_personal_revenue(basic_game: Game):
    # Arrange
    game = basic_game
    game.phase = Game.Phase.REVENUE
    game.sub_phase = Game.SubPhase.START
    game.save()
    rebel = Senator.objects.get(game=game, family_name="Cornelius")
    rebel.rebel = True
    rebel.add_concession(Concession.MINING)
    rebel.save()

    # Act
    tick(game.id)

    # Assert
    rebel.refresh_from_db()
    assert rebel.talents == 0
