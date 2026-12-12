import pytest
from rorapp.actions.collect_provincial_spoils import CollectProvincialSpoilsAction
from rorapp.classes.game_effect_item import GameEffect
from rorapp.classes.random_resolver import FakeRandomResolver
from rorapp.effects.meta.effect_executor import execute_effects_and_manage_actions
from rorapp.effects.redistribution_done import RedistributionDoneEffect
from rorapp.helpers.elect_governor import assign_governor
from rorapp.helpers.provinces import province_static_fields
from rorapp.models import AvailableAction, Faction, Game, Log, Province, Senator


def _setup_governor(
    game: Game, name: str = "Sicilia", developed: bool = False
) -> Senator:
    game.phase = Game.Phase.REVENUE
    game.sub_phase = Game.SubPhase.REDISTRIBUTION
    game.state_treasury = 200
    game.save()
    province = Province.objects.create(
        game=game, name=name, developed=developed, **province_static_fields(name)
    )
    governor = Senator.objects.filter(game=game, faction__position=1).order_by("id")[0]
    assign_governor(province, governor)
    governor.refresh_from_db()
    return governor


def _collect(governor: Senator, resolver: FakeRandomResolver, roll: int) -> bool:
    assert governor.faction_id is not None
    resolver.dice_rolls = [roll]
    return (
        CollectProvincialSpoilsAction()
        .execute(
            governor.game_id, governor.faction_id, {"Governor": governor.id}, resolver
        )
        .success
    )


def _spoils_offered_to(faction: Faction) -> bool:
    return AvailableAction.objects.filter(
        faction=faction, base_name=CollectProvincialSpoilsAction.NAME
    ).exists()


@pytest.mark.parametrize(
    "developed, roll, expected_talents",
    [
        (False, 4, 4),
        (True, 4, 8),
    ],
)
@pytest.mark.django_db
def test_governor_collects_the_spoils_of_his_province(
    basic_game: Game,
    resolver: FakeRandomResolver,
    developed: bool,
    roll: int,
    expected_talents: int,
):
    # Arrange
    governor = _setup_governor(basic_game, developed=developed)

    # Act
    _collect(governor, resolver, roll)

    # Assert
    governor.refresh_from_db()
    assert governor.talents == expected_talents


@pytest.mark.django_db
def test_the_state_pays_negative_spoils(
    basic_game: Game, resolver: FakeRandomResolver
):
    # Arrange
    governor = _setup_governor(basic_game, "Sardinia et Corsica")

    # Act
    _collect(governor, resolver, 2)

    # Assert
    governor.refresh_from_db()
    basic_game.refresh_from_db()
    assert governor.talents == 0
    assert basic_game.state_treasury == 197


@pytest.mark.django_db
def test_collecting_spoils_makes_the_governor_corrupt(
    basic_game: Game, resolver: FakeRandomResolver
):
    # Arrange
    governor = _setup_governor(basic_game)

    # Act
    _collect(governor, resolver, 4)

    # Assert
    governor.refresh_from_db()
    assert governor.has_status_item(Senator.StatusItem.CORRUPT)


@pytest.mark.django_db
def test_evil_omens_reduce_spoils(basic_game: Game, resolver: FakeRandomResolver):
    # Arrange
    governor = _setup_governor(basic_game)
    basic_game.add_effect(GameEffect.EVIL_OMENS)
    basic_game.save()

    # Act
    _collect(governor, resolver, 4)

    # Assert
    governor.refresh_from_db()
    assert governor.talents == 3


@pytest.mark.django_db
def test_a_governor_collects_spoils_only_once_per_turn(
    basic_game: Game, resolver: FakeRandomResolver
):
    # Arrange
    governor = _setup_governor(basic_game)
    _collect(governor, resolver, 4)

    # Act
    success = _collect(governor, resolver, 4)

    # Assert
    assert not success
    governor.refresh_from_db()
    assert governor.talents == 4


@pytest.mark.django_db
def test_spoils_are_offered_only_to_the_governors_faction(
    basic_game: Game, resolver: FakeRandomResolver
):
    # Arrange
    _setup_governor(basic_game)

    # Act
    execute_effects_and_manage_actions(basic_game.id, resolver)

    # Assert
    factions = Faction.objects.filter(game=basic_game).order_by("position")
    assert [_spoils_offered_to(f) for f in factions] == [True, False, False]


@pytest.mark.django_db
def test_an_unaligned_governor_cannot_collect_spoils(
    basic_game: Game, resolver: FakeRandomResolver
):
    # Arrange
    governor = _setup_governor(basic_game)
    governor.faction = None
    governor.save()

    # Act
    execute_effects_and_manage_actions(basic_game.id, resolver)

    # Assert
    assert not AvailableAction.objects.filter(
        game=basic_game, base_name=CollectProvincialSpoilsAction.NAME
    ).exists()


@pytest.mark.django_db
def test_spoils_can_be_collected_again_next_turn_but_corruption_stays(
    basic_game: Game, resolver: FakeRandomResolver
):
    # Arrange
    governor = _setup_governor(basic_game)
    _collect(governor, resolver, 4)

    # Act
    RedistributionDoneEffect().execute(basic_game.id, resolver)

    # Assert
    governor.refresh_from_db()
    assert not governor.has_status_item(Senator.StatusItem.COLLECTED_SPOILS)
    assert governor.has_status_item(Senator.StatusItem.CORRUPT)


@pytest.mark.parametrize(
    "name, roll, expected_text",
    [
        ("Sicilia", 4, "{governor} collected 4T of provincial spoils from Sicilia."),
        (
            "Sardinia et Corsica",
            5,
            "{governor} collected no provincial spoils from Sardinia et Corsica.",
        ),
        (
            "Sardinia et Corsica",
            2,
            "{governor} collected no provincial spoils from Sardinia et Corsica, costing the State 3T.",
        ),
    ],
)
@pytest.mark.django_db
def test_collecting_spoils_is_logged(
    basic_game: Game,
    resolver: FakeRandomResolver,
    name: str,
    roll: int,
    expected_text: str,
):
    # Arrange
    governor = _setup_governor(basic_game, name)

    # Act
    _collect(governor, resolver, roll)

    # Assert
    text = expected_text.format(governor=governor.display_name)
    assert Log.objects.filter(game=basic_game, text=text).exists()
