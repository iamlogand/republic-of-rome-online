import pytest

from rorapp.classes.faction_status_item import FactionStatusItem
from rorapp.classes.pending_decision_description import PendingDecisionDescription
from rorapp.classes.random_resolver import FakeRandomResolver
from rorapp.engine import rebuild_motion_measures, submit_action, tick
from rorapp.models import (
    Faction,
    Game,
    Legion,
    Log,
    Measure,
    Motion,
    Province,
    Senator,
    War,
)
from tests.helpers import complete_voting, create_test_motion


def _play(game: Game, faction: Faction, action: str) -> bool:
    return submit_action(game.id, faction.id, action, {}, FakeRandomResolver()).success


def _awaiting(game: Game) -> list[int]:
    return [
        f.position
        for f in game.factions.order_by("position")
        if f.has_status_item(FactionStatusItem.AWAITING_DECISION)
    ]


def _give_tribune(faction: Faction) -> None:
    faction.cards = ["tribune"]
    faction.save()


def _vote_on_tribune_motion(game: Game, owner: Faction) -> None:
    draft = game.motions.get(status=Motion.Status.BUILDING)
    assert draft.owner == owner
    entries = [
        {
            "type": Measure.Type.RAISE_FORCES,
            "parameters": {"legion_count": 1, "fleet_count": 0},
        }
    ]
    assert rebuild_motion_measures(game.id, draft.id, entries, owner)
    assert _play(game, owner, "Submit motion")
    complete_voting(game)
    tick(game.id, FakeRandomResolver())


@pytest.fixture
def closed_senate(senate_game: Game):
    presiding, second, third = senate_game.factions.order_by("position")
    _give_tribune(second)
    tick(senate_game.id, FakeRandomResolver())
    assert _play(senate_game, presiding, "Close Senate")
    senate_game.refresh_from_db()
    return senate_game, presiding, second, third


@pytest.mark.django_db
def test_everyone_but_the_presiding_magistrate_decides_whether_to_play_a_tribune(
    closed_senate,
):
    # Arrange
    game, _, second, third = closed_senate

    # Act
    decisions = game.pending_decisions.all()

    # Assert
    assert game.sub_phase == Game.SubPhase.ADJOURNMENT
    assert _awaiting(game) == [2, 3]
    assert {(d.faction, d.description) for d in decisions} == {
        (second, PendingDecisionDescription.PLAY_TRIBUNE),
        (third, PendingDecisionDescription.PLAY_TRIBUNE),
    }
    assert set(game.actions.values_list("faction__position", "base_name")) == {
        (2, "Propose with Tribune"),
        (2, "Skip"),
        (3, "Skip"),
    }


@pytest.mark.django_db
def test_faction_with_no_senators_in_rome_is_asked(senate_game: Game):
    # Arrange
    presiding, second, _ = senate_game.factions.order_by("position")
    second.senators.update(location="Sicilia")
    tick(senate_game.id, FakeRandomResolver())

    # Act
    _play(senate_game, presiding, "Close Senate")

    # Assert
    assert _awaiting(senate_game) == [2, 3]


@pytest.mark.django_db
def test_senate_closes_once_everyone_skips(closed_senate):
    # Arrange
    game, _, second, third = closed_senate
    assert _play(game, second, "Skip")
    game.refresh_from_db()
    assert game.sub_phase == Game.SubPhase.ADJOURNMENT

    # Act
    _play(game, third, "Skip")

    # Assert
    game.refresh_from_db()
    assert game.phase != Game.Phase.SENATE
    assert _awaiting(game) == []
    assert not any(
        s.has_title(Senator.Title.PRESIDING_MAGISTRATE) for s in game.senators.all()
    )


@pytest.mark.django_db
@pytest.mark.parametrize("free", [True, False])
def test_tribune_keeps_the_senate_open(closed_senate, free: bool):
    # Arrange
    game, presiding, second, third = closed_senate
    player = second
    if free:
        player = third
        senator = third.senators.first()
        senator.add_status_item(Senator.StatusItem.FREE_TRIBUNE)
        senator.save()

    # Act
    result = _play(game, player, "Propose with Tribune")

    # Assert
    assert result
    game.refresh_from_db()
    assert game.sub_phase == Game.SubPhase.OTHER_BUSINESS
    assert _awaiting(game) == []
    draft = game.motions.get(status=Motion.Status.BUILDING)
    assert draft.owner == player and draft.proposed_via_tribune
    assert Log.objects.filter(
        game=game,
        text__startswith=f"{player.display_name} played a Tribune, forcing the Senate to remain open.",
    ).exists()
    assert not game.actions.filter(
        faction=presiding, base_name__in=["Close Senate", "Call faction to vote"]
    ).exists()


@pytest.mark.django_db
def test_everyone_is_asked_again_after_the_tribune_motion(closed_senate):
    # Arrange
    game, _, second, third = closed_senate
    assert _play(game, third, "Skip")
    assert _play(game, second, "Propose with Tribune")

    # Act
    _vote_on_tribune_motion(game, second)

    # Assert
    game.refresh_from_db()
    assert game.sub_phase == Game.SubPhase.ADJOURNMENT
    assert _awaiting(game) == [2, 3]
    assert not game.motions.filter(status=Motion.Status.BUILDING).exists()


@pytest.mark.django_db
def test_everyone_is_asked_again_when_the_tribune_is_cancelled(closed_senate):
    # Arrange
    game, _, second, _ = closed_senate
    assert _play(game, second, "Propose with Tribune")

    # Act
    _play(game, second, "Cancel Tribune")

    # Assert
    game.refresh_from_db()
    assert game.sub_phase == Game.SubPhase.ADJOURNMENT
    assert _awaiting(game) == [2, 3]


@pytest.mark.django_db
def test_second_tribune_is_heard_before_the_senate_closes_again(closed_senate):
    # Arrange
    game, _, second, third = closed_senate
    _give_tribune(third)
    assert _play(game, second, "Propose with Tribune")
    assert _play(game, third, "Propose with Tribune")

    # Act
    _vote_on_tribune_motion(game, second)

    # Assert
    game.refresh_from_db()
    assert game.sub_phase == Game.SubPhase.OTHER_BUSINESS
    assert game.motions.get(status=Motion.Status.BUILDING).owner == third


@pytest.mark.django_db
def test_governorship_vacated_while_the_senate_is_kept_open_is_filled_first(
    closed_senate,
):
    # Arrange
    game, presiding, second, _ = closed_senate
    assert _play(game, second, "Propose with Tribune")
    Province.objects.create(game=game, name="Sicilia")

    # Act
    _vote_on_tribune_motion(game, second)

    # Assert
    game.refresh_from_db()
    assert game.sub_phase == Game.SubPhase.GOVERNOR_ELECTIONS
    assert game.motions.get(status=Motion.Status.BUILDING).owner == presiding


@pytest.mark.django_db
def test_everyone_is_asked_again_after_a_late_governor_election(closed_senate):
    # Arrange
    game, _, second, _ = closed_senate
    assert _play(game, second, "Propose with Tribune")
    province = Province.objects.create(game=game, name="Sicilia")
    _vote_on_tribune_motion(game, second)
    province.governor = Senator.objects.filter(game=game, faction=second).first()
    province.recently_elected = True
    province.save()

    # Act
    tick(game.id, FakeRandomResolver())

    # Assert
    game.refresh_from_db()
    assert game.sub_phase == Game.SubPhase.ADJOURNMENT
    assert _awaiting(game) == [2, 3]


@pytest.mark.django_db
def test_departure_of_the_presiding_magistrate_closes_the_senate_outright(
    senate_game: Game, resolver: FakeRandomResolver
):
    # Arrange
    commander = Senator.objects.get(titles__contains="Presiding Magistrate")
    commander.military = 5
    commander.save()
    for faction in senate_game.factions.all():
        _give_tribune(faction)
    war = War.objects.create(
        game=senate_game,
        name="Syrian War",
        index=0,
        land_strength=1,
        fleet_support=0,
        naval_strength=0,
        disaster_numbers=[],
        standoff_numbers=[],
        spoils=0,
        location="Asia",
        status=War.Status.ACTIVE,
    )
    legion = Legion.objects.create(game=senate_game, number=1)
    create_test_motion(
        senate_game,
        votes_yea=1,
        measure_type=Measure.Type.DEPLOY_FORCES,
        parameters={
            "commander": commander.id,
            "war": war.id,
            "legion_ids": [legion.id],
            "fleet_ids": [],
        },
    )
    complete_voting(senate_game)
    resolver.dice_rolls = [18]
    resolver.mortality_chits = [[]]
    resolver.land_casualty_order = [[]]
    resolver.veteran_order = [legion.name]

    # Act
    tick(senate_game.id, resolver)

    # Assert
    senate_game.refresh_from_db()
    assert senate_game.phase != Game.Phase.SENATE
