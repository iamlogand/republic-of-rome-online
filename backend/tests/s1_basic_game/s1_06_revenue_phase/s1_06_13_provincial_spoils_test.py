import pytest
from rorapp.actions.collect_provincial_spoils import CollectProvincialSpoilsAction
from rorapp.classes.game_effect_item import GameEffect
from rorapp.classes.random_resolver import FakeRandomResolver
from rorapp.effects.helpers.cold.elect_governor import assign_governor
from rorapp.effects.redistribution_done import RedistributionDoneEffect
from rorapp.engine import tick
from rorapp.game_state.game_state_snapshot import GameStateSnapshot
from rorapp.helpers.cold.provinces import province_static_fields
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
        CollectProvincialSpoilsAction.execute(
            governor.game_id,
            governor.faction_id,
            GameStateSnapshot(governor.game_id),
            {"Governor": governor.id},
            resolver,
        ).success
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
    tick(basic_game.id, resolver)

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
    tick(basic_game.id, resolver)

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
    resolver.dice_rolls = [1]

    # Act
    RedistributionDoneEffect.execute(
        basic_game.id, GameStateSnapshot(basic_game.id), resolver
    )

    # Assert
    governor.refresh_from_db()
    assert not governor.has_status_item(Senator.StatusItem.COLLECTED_SPOILS)
    assert governor.has_status_item(Senator.StatusItem.CORRUPT)


@pytest.mark.parametrize(
    "name, roll, already_corrupt, expected_text",
    [
        ("Sicilia", 4, False, "{governor} exploited Sicilia for 4T, becoming corrupt."),
        ("Sicilia", 4, True, "{governor} exploited Sicilia for 4T."),
        (
            "Sardinia et Corsica",
            5,
            False,
            "{governor} exploited Sardinia et Corsica but gained nothing, becoming corrupt.",
        ),
        (
            "Sardinia et Corsica",
            2,
            False,
            "{governor} exploited Sardinia et Corsica but gained nothing, costing the State 3T and becoming corrupt.",
        ),
        (
            "Sardinia et Corsica",
            2,
            True,
            "{governor} exploited Sardinia et Corsica but gained nothing, costing the State 3T.",
        ),
    ],
)
@pytest.mark.django_db
def test_collecting_spoils_is_logged(
    basic_game: Game,
    resolver: FakeRandomResolver,
    name: str,
    roll: int,
    already_corrupt: bool,
    expected_text: str,
):
    # Arrange
    governor = _setup_governor(basic_game, name)
    if already_corrupt:
        governor.add_status_item(Senator.StatusItem.CORRUPT)
        governor.save()

    # Act
    _collect(governor, resolver, roll)

    # Assert
    text = expected_text.format(governor=governor.display_name)
    assert Log.objects.filter(game=basic_game, text=text).exists()
