import pytest
from rorapp.classes.game_effect_item import GameEffect
from rorapp.classes.random_resolver import FakeRandomResolver
from rorapp.effects.helpers.cold.elect_governor import assign_governor
from rorapp.engine import tick
from rorapp.helpers.cold.provinces import province_static_fields
from rorapp.models import Game, Log, Province, Senator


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


@pytest.mark.parametrize(
    "name, developed, roll, expected_treasury",
    [
        ("Sicilia", False, 9, 307),
        ("Sicilia", True, 9, 311),
        ("Hispania Ulterior", False, 3, 296),
    ],
)
@pytest.mark.django_db
def test_governed_province_pays_its_state_income(
    revenue_game: Game,
    resolver: FakeRandomResolver,
    name: str,
    developed: bool,
    roll: int,
    expected_treasury: int,
):
    # Arrange
    _govern(_create_province(revenue_game, name, developed))
    resolver.dice_rolls = [roll]

    # Act
    tick(revenue_game.id, resolver)

    # Assert
    revenue_game.refresh_from_db()
    assert revenue_game.state_treasury == expected_treasury


@pytest.mark.django_db
def test_province_without_governor_pays_no_taxes(
    revenue_game: Game, resolver: FakeRandomResolver
):
    # Arrange
    _create_province(revenue_game, "Sicilia")

    # Act
    tick(revenue_game.id, resolver)

    # Assert
    revenue_game.refresh_from_db()
    assert revenue_game.state_treasury == 300
    assert not Log.objects.filter(
        game=revenue_game, text__contains="provinc"
    ).exists()


@pytest.mark.django_db
def test_a_rebel_governors_province_pays_no_taxes(
    revenue_game: Game, resolver: FakeRandomResolver
):
    # Arrange
    governor = _govern(_create_province(revenue_game, "Sicilia"))
    governor.rebel = True
    governor.save()

    # Act
    tick(revenue_game.id, resolver)

    # Assert
    revenue_game.refresh_from_db()
    assert revenue_game.state_treasury == 300


@pytest.mark.django_db
def test_unaligned_governor_collects_taxes(
    revenue_game: Game, resolver: FakeRandomResolver
):
    # Arrange
    governor = _govern(_create_province(revenue_game, "Sicilia"))
    governor.faction = None
    governor.save()
    resolver.dice_rolls = [9]

    # Act
    tick(revenue_game.id, resolver)

    # Assert
    revenue_game.refresh_from_db()
    assert revenue_game.state_treasury == 307


@pytest.mark.django_db
def test_evil_omens_reduce_the_total_rather_than_the_roll(
    revenue_game: Game, resolver: FakeRandomResolver
):
    # Arrange
    _govern(_create_province(revenue_game, "Hispania Ulterior"))
    revenue_game.add_effect(GameEffect.EVIL_OMENS)
    revenue_game.save()
    resolver.dice_rolls = [3]

    # Act
    tick(revenue_game.id, resolver)

    # Assert
    revenue_game.refresh_from_db()
    assert revenue_game.state_treasury == 295


@pytest.mark.parametrize(
    "hispania_roll, sicilia_roll, expected_text, expected_details",
    [
        (
            3,
            9,
            "The State collected 3T of provincial revenue.",
            ["Hispania Ulterior cost 4T.", "Sicilia paid 7T."],
        ),
        (
            1,
            2,
            "The State spent 2T subsidising its provinces.",
            ["Hispania Ulterior cost 2T.", "Sicilia paid 0T."],
        ),
    ],
)
@pytest.mark.django_db
def test_taxes_are_logged_as_one_entry_with_a_breakdown(
    revenue_game: Game,
    resolver: FakeRandomResolver,
    hispania_roll: int,
    sicilia_roll: int,
    expected_text: str,
    expected_details: list[str],
):
    # Arrange
    _govern(_create_province(revenue_game, "Hispania Ulterior"))
    _govern(_create_province(revenue_game, "Sicilia"))
    resolver.dice_rolls = [hispania_roll, sicilia_roll]

    # Act
    tick(revenue_game.id, resolver)

    # Assert
    log = Log.objects.get(game=revenue_game, text=expected_text)
    assert log.details == expected_details

