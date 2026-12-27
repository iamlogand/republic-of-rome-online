from typing import Callable, Optional, Sequence

import pytest
from rorapp.actions.declare_revolt import DeclareRevoltAction
from rorapp.classes.random_resolver import FakeRandomResolver
from rorapp.effects.meta.effect_executor import execute_effects_and_manage_actions
from rorapp.helpers.force_strength import force_strength
from rorapp.models import Campaign, Fleet, Game, Legion, Log, Senator, War

pytestmark = pytest.mark.usefixtures("civil_war_flag")


def _add_veterans(
    game: Game,
    numbers: Sequence[int],
    allegiance: Optional[str],
    campaign: Optional[Campaign] = None,
) -> None:
    senator = (
        Senator.objects.get(game=game, family_name=allegiance) if allegiance else None
    )
    for number in numbers:
        Legion.objects.create(
            game=game,
            number=number,
            veteran=True,
            allegiance=senator,
            campaign=campaign,
        )


def _add_senate_campaign(game: Game, commander_name: Optional[str]) -> Campaign:
    war = War.objects.create(
        game=game,
        name="1st Punic War",
        index=0,
        land_strength=10,
        fleet_support=5,
        naval_strength=0,
        spoils=35,
        location="Sicilia",
        status=War.Status.ACTIVE,
    )
    commander = None
    if commander_name:
        commander = Senator.objects.get(game=game, family_name=commander_name)
        commander.location = war.location
        commander.add_title(Senator.Title.PROCONSUL)
        commander.save()
    return Campaign.objects.create(game=game, war=war, commander=commander)


def _declare_and_end_phase(campaign: Campaign, resolver: FakeRandomResolver) -> None:
    game = campaign.game
    rebel = campaign.commander
    assert rebel is not None and rebel.faction is not None
    rebel.faction.treasury = 100
    rebel.faction.save()
    execute_effects_and_manage_actions(game.id, resolver)
    DeclareRevoltAction().execute(game.id, rebel.faction.id, {}, resolver)
    execute_effects_and_manage_actions(game.id, resolver)


def _legion_numbers(campaign: Campaign) -> list[int]:
    return list(
        Legion.objects.filter(campaign=campaign)
        .order_by("number")
        .values_list("number", flat=True)
    )


@pytest.mark.django_db
def test_veterans_in_the_reserve_desert_to_the_rebel_they_owe_allegiance(
    land_victor: Campaign, resolver: FakeRandomResolver
):
    # Arrange
    game = land_victor.game
    _add_veterans(game, [6, 7], "Cornelius")

    # Act
    _declare_and_end_phase(land_victor, resolver)

    # Assert
    assert _legion_numbers(land_victor) == [1, 2, 3, 4, 5, 6, 7]
    assert Log.objects.filter(
        game=game, text="2 legions (VI and VII) deserted to Cornelius."
    ).exists()


@pytest.mark.django_db
def test_deserting_veterans_strengthen_the_revolt(
    land_victor: Campaign, resolver: FakeRandomResolver
):
    # Arrange
    game = land_victor.game
    _add_veterans(game, [6, 7], "Cornelius")

    # Act
    _declare_and_end_phase(land_victor, resolver)

    # Assert
    rebel = Senator.objects.get(game=game, family_name="Cornelius")
    revolt = War.objects.get(game=game, primary_rebel=rebel)
    assert revolt.land_strength == force_strength(5 + 2 * 2, rebel.military)


@pytest.mark.django_db
def test_veterans_desert_a_senate_army_abroad(
    land_victor: Campaign, resolver: FakeRandomResolver
):
    # Arrange
    game = land_victor.game
    senate_army = _add_senate_campaign(game, "Manlius")
    Legion.objects.create(game=game, number=6, campaign=senate_army)
    _add_veterans(game, [7], "Cornelius", senate_army)

    # Act
    _declare_and_end_phase(land_victor, resolver)

    # Assert
    assert _legion_numbers(land_victor) == [1, 2, 3, 4, 5, 7]
    assert _legion_numbers(senate_army) == [6]


@pytest.mark.django_db
@pytest.mark.parametrize("allegiance", ["Manlius", None])
def test_other_veterans_stay_with_the_senate(
    land_victor: Campaign, resolver: FakeRandomResolver, allegiance: Optional[str]
):
    # Arrange
    _add_veterans(land_victor.game, [6], allegiance)

    # Act
    _declare_and_end_phase(land_victor, resolver)

    # Assert
    assert _legion_numbers(land_victor) == [1, 2, 3, 4, 5]


@pytest.mark.django_db
def test_an_uncommanded_army_that_deserts_entirely_leaves_no_campaign(
    land_victor: Campaign, resolver: FakeRandomResolver
):
    # Arrange
    game = land_victor.game
    senate_army = _add_senate_campaign(game, None)
    _add_veterans(game, [6], "Cornelius", senate_army)

    # Act
    _declare_and_end_phase(land_victor, resolver)

    # Assert
    assert _legion_numbers(land_victor) == [1, 2, 3, 4, 5, 6]
    assert not Campaign.objects.filter(id=senate_army.id).exists()


@pytest.mark.django_db
def test_an_uncommanded_army_with_fleets_left_keeps_its_campaign(
    land_victor: Campaign, resolver: FakeRandomResolver
):
    # Arrange
    game = land_victor.game
    senate_army = _add_senate_campaign(game, None)
    Fleet.objects.create(game=game, number=1, campaign=senate_army)
    _add_veterans(game, [6], "Cornelius", senate_army)

    # Act
    _declare_and_end_phase(land_victor, resolver)

    # Assert
    assert Campaign.objects.filter(id=senate_army.id).exists()
