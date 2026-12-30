from typing import Callable, Optional, Sequence

import pytest
from rorapp.helpers.hot.force_strength import force_strength
from rorapp.game_state.game_state_snapshot import GameStateSnapshot
from rorapp.actions.recall_veterans import RecallVeteransAction
from rorapp.classes.random_resolver import FakeRandomResolver
from rorapp.effects.meta.effect_executor import execute_effects_and_manage_actions
from rorapp.helpers.cold.declare_revolt import declare_revolt
from rorapp.models import (
    Campaign,
    Fleet,
    Game,
    Legion,
    Log,
    Senator,
    War,
    AvailableAction,
    Faction,
)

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


@pytest.fixture(autouse=True)
def rebel_can_afford_maintenance(land_victor: Campaign) -> None:
    assert land_victor.commander is not None
    faction = land_victor.commander.faction
    assert faction is not None
    faction.treasury = 100
    faction.save()


def _faction_of(game: Game, family_name: str) -> Faction:
    faction = Senator.objects.get(game=game, family_name=family_name).faction
    assert faction is not None
    return faction


def _send_army_against_revolt(game: Game) -> Campaign:
    commander = Senator.objects.get(game=game, family_name="Manlius")
    commander.location = "Italia"
    commander.save()
    return Campaign.objects.create(
        game=game,
        war=War.objects.get(game=game, primary_rebel__isnull=False),
        commander=commander,
    )


def _recall(
    game: Game, resolver: FakeRandomResolver, numbers: Sequence[int], destination: str
) -> bool:
    legion_ids = [
        str(l.id) for l in Legion.objects.filter(game=game, number__in=numbers)
    ]
    result = RecallVeteransAction().execute(
        game.id,
        _faction_of(game, "Manlius").id,
        {"Legions": legion_ids, "Destination": destination},
        resolver,
    )
    return result.success


def _legion_numbers(campaign: Campaign) -> list[int]:
    return list(
        Legion.objects.filter(campaign=campaign)
        .order_by("number")
        .values_list("number", flat=True)
    )


@pytest.mark.django_db
def test_veterans_in_the_reserve_desert_to_the_rebel_they_owe_allegiance(
    land_victor: Campaign, declare_and_end_phase: Callable[[Campaign], None]
):
    # Arrange
    game = land_victor.game
    _add_veterans(game, [6, 7], "Cornelius")

    # Act
    declare_and_end_phase(land_victor)

    # Assert
    assert _legion_numbers(land_victor) == [1, 2, 3, 4, 5, 6, 7]
    assert Log.objects.filter(
        game=game, text="2 legions (VI and VII) deserted to Cornelius."
    ).exists()


@pytest.mark.django_db
def test_deserting_veterans_strengthen_the_revolt(
    land_victor: Campaign, declare_and_end_phase: Callable[[Campaign], None]
):
    # Arrange
    game = land_victor.game
    _add_veterans(game, [6, 7], "Cornelius")

    # Act
    declare_and_end_phase(land_victor)

    # Assert
    rebel = Senator.objects.get(game=game, family_name="Cornelius")
    revolt = War.objects.get(game=game, primary_rebel=rebel)
    assert revolt.land_strength == force_strength(5 + 2 * 2, rebel.military)


@pytest.mark.django_db
def test_veterans_desert_a_senate_army_abroad(
    land_victor: Campaign, declare_and_end_phase: Callable[[Campaign], None]
):
    # Arrange
    game = land_victor.game
    senate_army = _add_senate_campaign(game, "Manlius")
    Legion.objects.create(game=game, number=6, campaign=senate_army)
    _add_veterans(game, [7], "Cornelius", senate_army)

    # Act
    declare_and_end_phase(land_victor)

    # Assert
    assert _legion_numbers(land_victor) == [1, 2, 3, 4, 5, 7]
    assert _legion_numbers(senate_army) == [6]


@pytest.mark.django_db
@pytest.mark.parametrize("allegiance", ["Manlius", None])
def test_other_veterans_stay_with_the_senate(
    land_victor: Campaign,
    declare_and_end_phase: Callable[[Campaign], None],
    allegiance: Optional[str],
):
    # Arrange
    _add_veterans(land_victor.game, [6], allegiance)

    # Act
    declare_and_end_phase(land_victor)

    # Assert
    assert _legion_numbers(land_victor) == [1, 2, 3, 4, 5]


@pytest.mark.django_db
def test_an_uncommanded_army_that_deserts_entirely_leaves_no_campaign(
    land_victor: Campaign, declare_and_end_phase: Callable[[Campaign], None]
):
    # Arrange
    game = land_victor.game
    senate_army = _add_senate_campaign(game, None)
    _add_veterans(game, [6], "Cornelius", senate_army)

    # Act
    declare_and_end_phase(land_victor)

    # Assert
    assert _legion_numbers(land_victor) == [1, 2, 3, 4, 5, 6]
    assert Campaign.objects.get(id=senate_army.id).dissolved


@pytest.mark.django_db
def test_an_uncommanded_army_with_fleets_left_keeps_its_campaign(
    land_victor: Campaign, declare_and_end_phase: Callable[[Campaign], None]
):
    # Arrange
    game = land_victor.game
    senate_army = _add_senate_campaign(game, None)
    Fleet.objects.create(game=game, number=1, campaign=senate_army)
    _add_veterans(game, [6], "Cornelius", senate_army)

    # Act
    declare_and_end_phase(land_victor)

    # Assert
    assert not Campaign.objects.get(id=senate_army.id).dissolved


@pytest.mark.django_db
def test_a_loyal_senators_veterans_can_leave_the_rebel_army_for_the_reserve(
    land_victor: Campaign,
    declare_and_end_phase: Callable[[Campaign], None],
    resolver: FakeRandomResolver,
):
    # Arrange
    game = land_victor.game
    _add_veterans(game, [6, 7], "Manlius", land_victor)
    declare_and_end_phase(land_victor)

    # Act
    recalled = _recall(game, resolver, [6], "Reserve forces")

    # Assert
    assert recalled
    assert _legion_numbers(land_victor) == [1, 2, 3, 4, 5, 7]
    assert Legion.objects.get(game=game, number=6).campaign is None
    rebel = Senator.objects.get(game=game, family_name="Cornelius")
    revolt = War.objects.get(game=game, primary_rebel=rebel)
    assert revolt.land_strength == force_strength(5 + 2, rebel.military)
    assert Log.objects.filter(
        game=game,
        text="1 legion (VI) deserted the rebel army and returned to the reserve forces.",
    ).exists()


@pytest.mark.django_db
def test_a_loyal_senators_veterans_can_join_an_army_facing_the_revolt(
    land_victor: Campaign,
    declare_and_end_phase: Callable[[Campaign], None],
    resolver: FakeRandomResolver,
):
    # Arrange
    game = land_victor.game
    _add_veterans(game, [6], "Manlius", land_victor)
    declare_and_end_phase(land_victor)
    senate_army = _send_army_against_revolt(game)

    # Act
    recalled = _recall(game, resolver, [6], str(senate_army.id))

    # Assert
    assert recalled
    assert _legion_numbers(senate_army) == [6]


@pytest.mark.django_db
def test_veterans_cannot_join_an_army_fighting_another_war(
    land_victor: Campaign,
    declare_and_end_phase: Callable[[Campaign], None],
    resolver: FakeRandomResolver,
):
    # Arrange
    game = land_victor.game
    _add_veterans(game, [6], "Manlius", land_victor)
    declare_and_end_phase(land_victor)
    other_army = _add_senate_campaign(game, "Manlius")

    # Act
    recalled = _recall(game, resolver, [6], str(other_army.id))

    # Assert
    assert not recalled
    assert _legion_numbers(land_victor) == [1, 2, 3, 4, 5, 6]


@pytest.mark.django_db
def test_only_a_factions_own_veterans_can_be_recalled(
    land_victor: Campaign,
    declare_and_end_phase: Callable[[Campaign], None],
    resolver: FakeRandomResolver,
):
    # Arrange
    game = land_victor.game
    _add_veterans(game, [6], "Manlius", land_victor)
    _add_veterans(game, [7], None, land_victor)
    declare_and_end_phase(land_victor)

    # Act
    recalled = _recall(game, resolver, [1, 6, 7], "Reserve forces")

    # Assert
    assert not recalled
    action = AvailableAction.objects.get(game=game, base_name="Recall veterans")
    assert action.faction == _faction_of(game, "Manlius")
    veteran = Legion.objects.get(game=game, number=6)
    assert [o["value"] for o in action.field_descriptors[0]["options"]] == [veteran.id]


@pytest.mark.django_db
def test_veterans_cannot_be_recalled_before_the_primary_rebel_is_determined(
    land_victor: Campaign, resolver: FakeRandomResolver
):
    # Arrange
    game = land_victor.game
    _add_veterans(game, [6], "Manlius", land_victor)
    rebel = Senator.objects.get(game=game, family_name="Cornelius")
    execute_effects_and_manage_actions(game.id, resolver)

    # Act
    declare_revolt(land_victor)

    # Assert
    rebel.refresh_from_db()
    assert rebel.rebel
    assert not RecallVeteransAction().is_allowed(
        GameStateSnapshot(game.id), _faction_of(game, "Manlius").id
    )


@pytest.mark.django_db
def test_veterans_cannot_be_recalled_while_the_rebel_releases_legions(
    land_victor: Campaign, declare_and_end_phase: Callable[[Campaign], None]
):
    # Arrange
    game = land_victor.game
    _add_veterans(game, [6], "Manlius", land_victor)
    declare_and_end_phase(land_victor)
    game.refresh_from_db()
    game.phase = Game.Phase.REVENUE

    # Act
    game.sub_phase = Game.SubPhase.REBEL_LEGIONS_RELEASE
    game.save()

    # Assert
    assert not RecallVeteransAction().is_allowed(
        GameStateSnapshot(game.id), _faction_of(game, "Manlius").id
    )
