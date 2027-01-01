import pytest
from rorapp.classes.game_effect_item import GameEffect
from rorapp.classes.random_resolver import FakeRandomResolver
from rorapp.effects.redistribution_done import RedistributionDoneEffect
from rorapp.effects.helpers.cold.elect_governor import assign_governor
from rorapp.game_state.game_state_snapshot import GameStateSnapshot
from rorapp.helpers.cold.provinces import province_static_fields
from rorapp.models import Game, Log, Province, Senator


@pytest.fixture
def redistribution_game(basic_game: Game) -> Game:
    basic_game.phase = Game.Phase.REVENUE
    basic_game.sub_phase = Game.SubPhase.REDISTRIBUTION
    basic_game.save()
    return basic_game


def _create_province(game: Game, name: str, developed: bool = False) -> Province:
    return Province.objects.create(
        game=game, name=name, developed=developed, **province_static_fields(name)
    )


def _govern(province: Province) -> Senator:
    governor = Senator.objects.filter(
        game=province.game, alive=True, location="Rome"
    ).order_by("id")[0]
    assign_governor(province, governor)
    return governor


def _end_redistribution(game: Game, resolver: FakeRandomResolver) -> None:
    RedistributionDoneEffect.execute(game.id, GameStateSnapshot(game.id), resolver)


@pytest.mark.parametrize(
    "corrupt, roll, expected_developed",
    [
        (False, 5, True),
        (False, 4, False),
        (True, 6, True),
        (True, 5, False),
    ],
)
@pytest.mark.django_db
def test_an_honest_governor_adds_one_to_the_development_roll(
    redistribution_game: Game,
    resolver: FakeRandomResolver,
    corrupt: bool,
    roll: int,
    expected_developed: bool,
):
    # Arrange
    province = _create_province(redistribution_game, "Sicilia")
    governor = _govern(province)
    if corrupt:
        governor.add_status_item(Senator.StatusItem.CORRUPT)
        governor.save()
    resolver.dice_rolls = [roll]

    # Act
    _end_redistribution(redistribution_game, resolver)

    # Assert
    province.refresh_from_db()
    assert province.developed == expected_developed


@pytest.mark.django_db
def test_the_governor_of_a_developed_province_gains_three_influence(
    redistribution_game: Game, resolver: FakeRandomResolver
):
    # Arrange
    governor = _govern(_create_province(redistribution_game, "Sicilia"))
    influence = governor.influence
    resolver.dice_rolls = [6]

    # Act
    _end_redistribution(redistribution_game, resolver)

    # Assert
    governor.refresh_from_db()
    assert governor.influence == influence + 3


@pytest.mark.django_db
def test_evil_omens_lower_the_development_roll(
    redistribution_game: Game, resolver: FakeRandomResolver
):
    # Arrange
    province = _create_province(redistribution_game, "Sicilia")
    _govern(province)
    redistribution_game.add_effect(GameEffect.EVIL_OMENS)
    redistribution_game.save()
    resolver.dice_rolls = [5]

    # Act
    _end_redistribution(redistribution_game, resolver)

    # Assert
    province.refresh_from_db()
    assert not province.developed


@pytest.mark.django_db
def test_a_governor_develops_his_province_before_his_term_ends(
    redistribution_game: Game, resolver: FakeRandomResolver
):
    # Arrange
    province = _create_province(redistribution_game, "Sicilia")
    governor = _govern(province)
    influence = governor.influence
    province.term = 1
    province.save()
    resolver.dice_rolls = [6]

    # Act
    _end_redistribution(redistribution_game, resolver)

    # Assert
    province.refresh_from_db()
    governor.refresh_from_db()
    assert province.developed
    assert province.governor_id is None
    assert governor.influence == influence + 3


@pytest.mark.django_db
def test_developed_and_ungoverned_provinces_do_not_roll(
    redistribution_game: Game, resolver: FakeRandomResolver
):
    # Arrange
    _govern(_create_province(redistribution_game, "Sicilia", developed=True))
    ungoverned = _create_province(redistribution_game, "Sardinia et Corsica")

    # Act
    _end_redistribution(redistribution_game, resolver)

    # Assert
    ungoverned.refresh_from_db()
    assert not ungoverned.developed


@pytest.mark.django_db
def test_a_rebel_governor_does_not_roll(
    redistribution_game: Game, resolver: FakeRandomResolver
):
    # Arrange
    province = _create_province(redistribution_game, "Sicilia")
    governor = _govern(province)
    governor.rebel = True
    governor.save()
    resolver.dice_rolls = [6]

    # Act
    _end_redistribution(redistribution_game, resolver)

    # Assert
    province.refresh_from_db()
    assert not province.developed


@pytest.mark.django_db
def test_nothing_is_logged_when_no_province_is_developed(
    redistribution_game: Game, resolver: FakeRandomResolver
):
    # Arrange
    _govern(_create_province(redistribution_game, "Sicilia"))
    resolver.dice_rolls = [1]

    # Act
    _end_redistribution(redistribution_game, resolver)

    # Assert
    assert not Log.objects.filter(
        game=redistribution_game, text__contains="develop"
    ).exists()


@pytest.mark.parametrize(
    "rolls, expected_text, expected_details",
    [
        (
            [6, 1],
            "Sardinia et Corsica was developed.",
            [
                "{first} developed Sardinia et Corsica and gained 3 influence.",
                "Sicilia was not developed.",
            ],
        ),
        (
            [6, 6],
            "Sardinia et Corsica and Sicilia were developed.",
            [
                "{first} developed Sardinia et Corsica and gained 3 influence.",
                "{second} developed Sicilia and gained 3 influence.",
            ],
        ),
    ],
)
@pytest.mark.django_db
def test_province_development_is_logged_as_one_entry(
    redistribution_game: Game,
    resolver: FakeRandomResolver,
    rolls: list[int],
    expected_text: str,
    expected_details: list[str],
):
    # Arrange
    first = _govern(_create_province(redistribution_game, "Sardinia et Corsica"))
    second = _govern(_create_province(redistribution_game, "Sicilia"))
    first_roll, second_roll = rolls
    resolver.dice_rolls = [first_roll, second_roll]

    # Act
    _end_redistribution(redistribution_game, resolver)

    # Assert
    log = Log.objects.get(game=redistribution_game, text=expected_text)
    assert log.details == [
        detail.format(first=first.display_name, second=second.display_name)
        for detail in expected_details
    ]
