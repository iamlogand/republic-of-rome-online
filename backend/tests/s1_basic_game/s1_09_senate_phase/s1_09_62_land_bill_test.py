import pytest
from rorapp.actions.veto_with_tribune import VetoWithTribuneAction
from rorapp.actions.vote_nay import VoteNayAction
from rorapp.classes.faction_status_item import FactionStatusItem
from rorapp.classes.game_effect_item import GameEffect
from rorapp.classes.random_resolver import FakeRandomResolver
from rorapp.effects.meta.effect_executor import execute_effects_and_manage_actions
from rorapp.game_state.game_state_projection import GameStateProjection
from rorapp.game_state.game_state_snapshot import GameStateSnapshot
from rorapp.helpers.active_motion import has_unavailable_proposal
from rorapp.measures.pass_land_bill import PassLandBillMeasure
from rorapp.models import Game, Measure, Senator
from tests.helpers import create_test_motion


def _setup_land_bill_vote(game: Game, bill_type: str, yea: int, nay: int) -> tuple:
    senators = list(Senator.objects.filter(game=game, alive=True))
    sponsor = senators[0]
    cosponsor = senators[1]
    create_test_motion(
        game,
        votes_yea=yea,
        votes_nay=nay,
        measure_type=Measure.Type.PASS_LAND_BILL,
        parameters={
            "bill_type": bill_type,
            "sponsor": sponsor.id,
            "cosponsor": cosponsor.id,
        },
        senator_roles={"named": [sponsor.id, cosponsor.id]},
    )
    for faction in game.factions.all():
        faction.add_status_item(FactionStatusItem.DONE)
        faction.save()
    return sponsor, cosponsor


@pytest.mark.django_db
def test_land_bill_type_i_pass_reduces_unrest(
    senate_game: Game, resolver: FakeRandomResolver
):
    # Arrange
    game = senate_game
    game.unrest = 3
    game.save()
    _setup_land_bill_vote(game, "I", 15, 0)

    # Act
    execute_effects_and_manage_actions(game.id, resolver)

    # Assert
    game.refresh_from_db()
    assert game.unrest == 2


@pytest.mark.django_db
def test_land_bill_type_ii_pass_reduces_unrest_by_2(
    senate_game: Game, resolver: FakeRandomResolver
):
    # Arrange
    game = senate_game
    game.unrest = 5
    game.save()
    _setup_land_bill_vote(game, "II", 15, 0)

    # Act
    execute_effects_and_manage_actions(game.id, resolver)

    # Assert
    game.refresh_from_db()
    assert game.unrest == 3


@pytest.mark.django_db
def test_land_bill_type_iii_pass_reduces_unrest_by_3(
    senate_game: Game, resolver: FakeRandomResolver
):
    # Arrange
    game = senate_game
    game.unrest = 5
    game.save()
    _setup_land_bill_vote(game, "III", 15, 0)

    # Act
    execute_effects_and_manage_actions(game.id, resolver)

    # Assert
    game.refresh_from_db()
    assert game.unrest == 2


@pytest.mark.django_db
def test_land_bill_pass_places_effect_marker(
    senate_game: Game, resolver: FakeRandomResolver
):
    # Arrange
    game = senate_game
    _setup_land_bill_vote(game, "II", 15, 0)

    # Act
    execute_effects_and_manage_actions(game.id, resolver)

    # Assert
    game.refresh_from_db()
    assert game.count_effect(GameEffect.LAND_BILL_2) == 1


@pytest.mark.django_db
def test_land_bill_pass_increases_sponsor_popularity(
    senate_game: Game, resolver: FakeRandomResolver
):
    # Arrange
    game = senate_game
    sponsor, _ = _setup_land_bill_vote(game, "II", 15, 0)
    initial_pop = sponsor.popularity

    # Act
    execute_effects_and_manage_actions(game.id, resolver)

    # Assert
    sponsor.refresh_from_db()
    assert sponsor.popularity == initial_pop + 2


@pytest.mark.django_db
def test_land_bill_pass_increases_cosponsor_popularity(
    senate_game: Game, resolver: FakeRandomResolver
):
    # Arrange
    game = senate_game
    _, cosponsor = _setup_land_bill_vote(game, "II", 15, 0)
    initial_pop = cosponsor.popularity

    # Act
    execute_effects_and_manage_actions(game.id, resolver)

    # Assert
    cosponsor.refresh_from_db()
    assert cosponsor.popularity == initial_pop + 1


@pytest.mark.django_db
def test_land_bill_pass_type_iii_sponsor_popularity(
    senate_game: Game, resolver: FakeRandomResolver
):
    # Arrange
    game = senate_game
    sponsor, _ = _setup_land_bill_vote(game, "III", 15, 0)
    initial_pop = sponsor.popularity

    # Act
    execute_effects_and_manage_actions(game.id, resolver)

    # Assert
    sponsor.refresh_from_db()
    assert sponsor.popularity == initial_pop + 4


@pytest.mark.django_db
def test_land_bill_pass_voted_nay_reduces_popularity(
    senate_game: Game, resolver: FakeRandomResolver
):
    # Arrange
    game = senate_game
    senators = list(Senator.objects.filter(game=game, alive=True))
    sponsor = senators[0]
    cosponsor = senators[1]
    create_test_motion(
        game,
        measure_type=Measure.Type.PASS_LAND_BILL,
        parameters={
            "bill_type": "II",
            "sponsor": sponsor.id,
            "cosponsor": cosponsor.id,
        },
        senator_roles={"named": [sponsor.id, cosponsor.id]},
    )
    faction = game.factions.first()
    assert faction is not None
    faction.add_status_item(FactionStatusItem.CALLED_TO_VOTE)
    faction.save()
    voter = faction.senators.first()
    assert voter is not None
    initial_pop = voter.popularity

    # Act
    VoteNayAction().execute(game.id, faction.id, {}, resolver)

    # Assert
    voter.refresh_from_db()
    assert voter.popularity == initial_pop - 1


@pytest.mark.django_db
def test_land_bill_pass_blocks_same_type_reproposal(
    senate_game: Game, resolver: FakeRandomResolver
):
    # Arrange
    game = senate_game
    _setup_land_bill_vote(game, "II", 15, 0)

    # Act
    execute_effects_and_manage_actions(game.id, resolver)

    # Assert
    game.refresh_from_db()
    assert has_unavailable_proposal(game, Measure.Type.PASS_LAND_BILL, {"bill_type": "II"})


@pytest.mark.django_db
@pytest.mark.parametrize(
    ("marker_count", "expected_available"),
    ((1, True), (2, True), (3, False)),
)
def test_type_iii_land_bill_schema_respects_available_markers(
    senate_game: Game,
    marker_count: int,
    expected_available: bool,
):
    # Arrange
    game = senate_game
    for _ in range(marker_count):
        game.add_effect(GameEffect.LAND_BILL_3)
    game.save()
    projection = GameStateProjection(GameStateSnapshot(game.id))

    # Act
    options = PassLandBillMeasure.get_options(projection)

    # Assert
    available_types = {o["id"] for o in options["bill_type"] if o.get("available", True)}
    assert ("III" in available_types) is expected_available


@pytest.mark.django_db
@pytest.mark.parametrize(
    ("marker_count", "expected_valid"),
    ((1, True), (2, True), (3, False)),
)
def test_type_iii_land_bill_proposal_respects_available_markers(
    senate_game: Game,
    marker_count: int,
    expected_valid: bool,
):
    # Arrange
    game = senate_game
    for _ in range(marker_count):
        game.add_effect(GameEffect.LAND_BILL_3)
    game.save()
    senators = list(Senator.objects.filter(game=game, alive=True)[:2])
    projection = GameStateProjection(GameStateSnapshot(game.id))

    # Act
    errors = PassLandBillMeasure.validate(
        projection,
        {
            "bill_type": "III",
            "sponsor": senators[0].id,
            "cosponsor": senators[1].id,
        },
    )

    # Assert
    if expected_valid:
        assert errors == []
    else:
        assert any("Invalid land bill type" in e for e in errors)


@pytest.mark.django_db
def test_land_bill_fail_blocks_same_type_reproposal(
    senate_game: Game, resolver: FakeRandomResolver
):
    # Arrange
    game = senate_game
    _setup_land_bill_vote(game, "I", 0, 15)

    # Act
    execute_effects_and_manage_actions(game.id, resolver)

    # Assert
    game.refresh_from_db()
    assert has_unavailable_proposal(game, Measure.Type.PASS_LAND_BILL, {"bill_type": "I"})


@pytest.mark.django_db
def test_land_bill_veto_blocks_same_type_reproposal(
    senate_game: Game, resolver: FakeRandomResolver
):
    # Arrange
    game = senate_game
    senators = list(Senator.objects.filter(game=game, alive=True))
    sponsor = senators[0]
    cosponsor = senators[1]
    create_test_motion(
        game,
        measure_type=Measure.Type.PASS_LAND_BILL,
        parameters={
            "bill_type": "I",
            "sponsor": sponsor.id,
            "cosponsor": cosponsor.id,
        },
        senator_roles={"named": [sponsor.id, cosponsor.id]},
    )
    non_pm_faction = next(
        f
        for f in game.factions.all()
        if not any(
            s.has_title(Senator.Title.PRESIDING_MAGISTRATE) for s in f.senators.all()
        )
    )
    non_pm_faction.cards = ["tribune"]
    non_pm_faction.save()

    # Act
    VetoWithTribuneAction().execute(game.id, non_pm_faction.id, {}, resolver)

    # Assert
    game.refresh_from_db()
    assert has_unavailable_proposal(game, Measure.Type.PASS_LAND_BILL, {"bill_type": "I"})


@pytest.mark.django_db
def test_land_bill_fail_does_not_place_effect_marker(
    senate_game: Game, resolver: FakeRandomResolver
):
    # Arrange
    game = senate_game
    _setup_land_bill_vote(game, "II", 0, 15)

    # Act
    execute_effects_and_manage_actions(game.id, resolver)

    # Assert
    game.refresh_from_db()
    assert game.count_effect(GameEffect.LAND_BILL_2) == 0


@pytest.mark.django_db
def test_land_bill_type_i_unrest_capped_at_zero(
    senate_game: Game, resolver: FakeRandomResolver
):
    # Arrange
    game = senate_game
    game.unrest = 0
    game.save()
    _setup_land_bill_vote(game, "I", 15, 0)

    # Act
    execute_effects_and_manage_actions(game.id, resolver)

    # Assert
    game.refresh_from_db()
    assert game.unrest == 0
