import pytest
from rorapp.actions.veto_with_tribune import VetoWithTribuneAction
from rorapp.actions.vote_yea import VoteYeaAction
from rorapp.classes.faction_status_item import FactionStatusItem
from rorapp.classes.game_effect_item import GameEffect
from rorapp.classes.random_resolver import FakeRandomResolver
from rorapp.effects.meta.effect_executor import execute_effects_and_manage_actions
from rorapp.helpers.active_motion import has_unavailable_proposal
from rorapp.models import Game, Measure, Senator
from tests.helpers import create_test_motion


def _setup_repeal_vote(game: Game, bill_type: str, yea: int, nay: int) -> Senator:
    senator = Senator.objects.filter(game=game, alive=True).first()
    assert senator is not None
    create_test_motion(
        game,
        votes_yea=yea,
        votes_nay=nay,
        measure_type=Measure.Type.REPEAL_LAND_BILL,
        parameters={
            "bill_type": bill_type,
            "sponsor": senator.id,
        },
        senator_roles={"named": [senator.id]},
    )
    for faction in game.factions.all():
        faction.add_status_item(FactionStatusItem.DONE)
        faction.save()
    return senator


@pytest.mark.django_db
def test_land_bill_repeal_pass_removes_effect_marker(
    senate_game: Game, resolver: FakeRandomResolver
):
    # Arrange
    game = senate_game
    game.add_effect(GameEffect.LAND_BILL_2)
    game.save()
    _setup_repeal_vote(game, "II", 15, 0)

    # Act
    execute_effects_and_manage_actions(game.id, resolver)

    # Assert
    game.refresh_from_db()
    assert game.count_effect(GameEffect.LAND_BILL_2) == 0


@pytest.mark.django_db
def test_land_bill_repeal_pass_increases_unrest(
    senate_game: Game, resolver: FakeRandomResolver
):
    # Arrange
    game = senate_game
    game.unrest = 1
    game.add_effect(GameEffect.LAND_BILL_2)
    game.save()
    _setup_repeal_vote(game, "II", 15, 0)

    # Act
    execute_effects_and_manage_actions(game.id, resolver)

    # Assert
    game.refresh_from_db()
    assert game.unrest == 3


@pytest.mark.django_db
def test_land_bill_repeal_pass_reduces_sponsor_popularity(
    senate_game: Game, resolver: FakeRandomResolver
):
    # Arrange
    game = senate_game
    game.add_effect(GameEffect.LAND_BILL_2)
    game.save()
    sponsor = _setup_repeal_vote(game, "II", 15, 0)
    sponsor.popularity = 5
    sponsor.save()

    # Act
    execute_effects_and_manage_actions(game.id, resolver)

    # Assert
    sponsor.refresh_from_db()
    assert sponsor.popularity == 3


@pytest.mark.django_db
def test_land_bill_repeal_pass_type_iii_sponsor_popularity(
    senate_game: Game, resolver: FakeRandomResolver
):
    # Arrange
    game = senate_game
    game.add_effect(GameEffect.LAND_BILL_3)
    game.save()
    sponsor = _setup_repeal_vote(game, "III", 15, 0)
    sponsor.popularity = 8
    sponsor.save()

    # Act
    execute_effects_and_manage_actions(game.id, resolver)

    # Assert
    sponsor.refresh_from_db()
    assert sponsor.popularity == 4


@pytest.mark.django_db
def test_land_bill_repeal_pass_voted_yea_non_sponsor_loses_popularity(
    senate_game: Game, resolver: FakeRandomResolver
):
    # Arrange
    game = senate_game
    senators = list(Senator.objects.filter(game=game, alive=True))
    sponsor = senators[0]
    create_test_motion(
        game,
        measure_type=Measure.Type.REPEAL_LAND_BILL,
        parameters={
            "bill_type": "II",
            "sponsor": sponsor.id,
        },
        senator_roles={"named": [sponsor.id]},
    )
    faction = game.factions.first()
    assert faction is not None
    faction.add_status_item(FactionStatusItem.CALLED_TO_VOTE)
    faction.save()
    voter = faction.senators.first()
    assert voter is not None
    initial_pop = voter.popularity

    # Act
    VoteYeaAction().execute(game.id, faction.id, {}, resolver)

    # Assert
    voter.refresh_from_db()
    assert voter.popularity == initial_pop - 1


@pytest.mark.django_db
def test_land_bill_repeal_pass_only_removes_one_marker(
    senate_game: Game, resolver: FakeRandomResolver
):
    # Arrange
    game = senate_game
    game.add_effect(GameEffect.LAND_BILL_2)
    game.add_effect(GameEffect.LAND_BILL_2)
    game.save()
    _setup_repeal_vote(game, "II", 15, 0)

    # Act
    execute_effects_and_manage_actions(game.id, resolver)

    # Assert
    game.refresh_from_db()
    assert game.count_effect(GameEffect.LAND_BILL_2) == 1


@pytest.mark.django_db
def test_land_bill_repeal_pass_blocks_second_repeal(
    senate_game: Game, resolver: FakeRandomResolver
):
    # Arrange
    game = senate_game
    game.add_effect(GameEffect.LAND_BILL_2)
    game.save()
    _setup_repeal_vote(game, "II", 15, 0)

    # Act
    execute_effects_and_manage_actions(game.id, resolver)

    # Assert
    game.refresh_from_db()
    assert has_unavailable_proposal(game, Measure.Type.REPEAL_LAND_BILL, {"bill_type": "II"})


@pytest.mark.django_db
def test_land_bill_repeal_fail_blocks_second_repeal(
    senate_game: Game, resolver: FakeRandomResolver
):
    # Arrange
    game = senate_game
    game.add_effect(GameEffect.LAND_BILL_2)
    game.save()
    _setup_repeal_vote(game, "II", 0, 15)

    # Act
    execute_effects_and_manage_actions(game.id, resolver)

    # Assert
    game.refresh_from_db()
    assert has_unavailable_proposal(game, Measure.Type.REPEAL_LAND_BILL, {"bill_type": "II"})


@pytest.mark.django_db
def test_land_bill_repeal_veto_blocks_second_repeal(
    senate_game: Game, resolver: FakeRandomResolver
):
    # Arrange
    game = senate_game
    game.add_effect(GameEffect.LAND_BILL_2)
    game.save()
    sponsor = Senator.objects.filter(game=game, alive=True).first()
    assert sponsor is not None
    sponsor.popularity = 3
    sponsor.save()
    create_test_motion(
        game,
        measure_type=Measure.Type.REPEAL_LAND_BILL,
        parameters={
            "bill_type": "II",
            "sponsor": sponsor.id,
        },
        senator_roles={"named": [sponsor.id]},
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
    assert has_unavailable_proposal(game, Measure.Type.REPEAL_LAND_BILL, {"bill_type": "II"})


@pytest.mark.django_db
def test_land_bill_repeal_fail_keeps_effect_marker(
    senate_game: Game, resolver: FakeRandomResolver
):
    # Arrange
    game = senate_game
    game.add_effect(GameEffect.LAND_BILL_2)
    game.save()
    _setup_repeal_vote(game, "II", 0, 15)

    # Act
    execute_effects_and_manage_actions(game.id, resolver)

    # Assert
    game.refresh_from_db()
    assert game.count_effect(GameEffect.LAND_BILL_2) == 1
