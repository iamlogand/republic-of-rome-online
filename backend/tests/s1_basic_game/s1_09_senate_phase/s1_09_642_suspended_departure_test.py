import pytest

from rorapp.classes.random_resolver import FakeRandomResolver
from rorapp.engine import (
    rebuild_motion_measures,
    submit_action,
    submit_motion_for_voting,
    tick,
)
from rorapp.engine.measure_pipeline import is_motion_valid
from rorapp.models import Faction, Game, Legion, Log, Measure, Motion, Senator, War
from tests.helpers import complete_voting, create_test_motion


def _play(game: Game, faction: Faction, action: str) -> bool:
    return submit_action(game.id, faction.id, action, {}, FakeRandomResolver()).success


def _presiding_magistrate(game: Game) -> Senator:
    return game.senators.get(
        titles__contains=Senator.Title.PRESIDING_MAGISTRATE.value
    )


def _deployment(commander: Senator, war: War, legion: Legion) -> dict:
    return {
        "type": Measure.Type.DEPLOY_FORCES,
        "parameters": {
            "commander": commander.id,
            "war": war.id,
            "legion_ids": [legion.id],
            "fleet_ids": [],
        },
    }


def _propose(game: Game, owner: Faction, measure: dict) -> Motion:
    draft = game.motions.get(status=Motion.Status.BUILDING)
    assert draft.owner == owner
    assert rebuild_motion_measures(game.id, draft.id, [measure], owner)
    draft.refresh_from_db()
    assert submit_motion_for_voting(game.id, draft, owner) == (True, "")
    tick(game.id, FakeRandomResolver())
    return draft


def _raise_forces() -> dict:
    return {
        "type": Measure.Type.RAISE_FORCES,
        "parameters": {"legion_count": 1, "fleet_count": 0},
    }


def _resolve_vote(
    game: Game, *, passed: bool, resolver: FakeRandomResolver | None = None
) -> None:
    motion = game.motions.get(status=Motion.Status.VOTING)
    motion.vote_modifiers = {"popular_appeal_yea": 1} if passed else {}
    motion.save(update_fields=["vote_modifiers"])
    complete_voting(game)
    tick(game.id, resolver or FakeRandomResolver())


@pytest.fixture
def departure_vote(senate_game: Game):
    """The presiding magistrate has proposed taking the only legion to war."""
    commander = _presiding_magistrate(senate_game)
    commander.military = 5
    commander.save()
    Faction.objects.filter(game=senate_game).update(cards=["tribune"])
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
    legion = Legion.objects.create(game=senate_game, number=1, recently_raised=False)
    tick(senate_game.id, FakeRandomResolver())
    presiding = senate_game.factions.get(position=1)
    motion = _propose(senate_game, presiding, _deployment(commander, war, legion))
    return senate_game, motion, commander, war, legion


@pytest.mark.django_db
def test_vote_resumes_where_it_left_off_after_the_tribune_proposal(departure_vote):
    # Arrange
    game, motion, commander, _, _ = departure_vote
    presiding, second, _ = game.factions.order_by("position")
    assert _play(game, presiding, "Vote yea")
    motion.refresh_from_db()
    votes = motion.senator_votes

    # Act
    played = _play(game, second, "Propose with Tribune")
    motion.refresh_from_db()
    status_while_waiting = motion.status
    _propose(game, second, _raise_forces())
    _resolve_vote(game, passed=True)

    # Assert
    assert played
    assert status_while_waiting == Motion.Status.INTERRUPTED
    motion.refresh_from_db()
    assert motion.status == Motion.Status.VOTING
    assert votes and motion.senator_votes == votes
    assert motion.is_faction_done_voting(presiding.id)
    assert not motion.is_faction_done_voting(second.id)
    assert not game.motions.filter(status=Motion.Status.BUILDING).exists()
    description = f"Deploy {commander.display_name} with command of 1 Legion (I) to the Syrian War"
    texts = list(Log.objects.filter(game=game).values_list("text", flat=True))
    assert (
        f"{second.display_name} played a Tribune to suspend voting until their proposal has been acted upon."
        in texts
    )
    assert f"The vote resumed on the motion: {description}." in texts


@pytest.mark.django_db
def test_resumed_departure_can_pass_and_close_the_senate(
    departure_vote, resolver: FakeRandomResolver
):
    # Arrange
    game, motion, _, _, legion = departure_vote
    second = game.factions.get(position=2)
    assert _play(game, second, "Propose with Tribune")
    _propose(game, second, _raise_forces())
    _resolve_vote(game, passed=False)
    resolver.dice_rolls = [18]
    resolver.mortality_chits = [[]]
    resolver.land_casualty_order = [[]]
    resolver.veteran_order = [legion.name]

    # Act
    _resolve_vote(game, passed=True, resolver=resolver)

    # Assert
    motion.refresh_from_db()
    game.refresh_from_db()
    assert motion.status == Motion.Status.PASSED
    assert game.phase != Game.Phase.SENATE


@pytest.mark.django_db
def test_departure_fails_if_the_tribune_proposal_disbands_its_forces(departure_vote):
    # Arrange
    game, motion, commander, _, legion = departure_vote
    presiding, second, _ = game.factions.order_by("position")
    assert _play(game, second, "Propose with Tribune")
    disbandment = {
        "type": Measure.Type.DISBAND_FORCES,
        "parameters": {"legion_ids": [legion.id], "fleet_ids": []},
    }
    _propose(game, second, disbandment)

    # Act
    _resolve_vote(game, passed=True)

    # Assert
    motion.refresh_from_db()
    commander.refresh_from_db()
    assert motion.status == Motion.Status.INVALIDATED
    assert commander.location == "Rome"
    assert not commander.has_status_item(Senator.StatusItem.UNANIMOUSLY_DEFEATED)
    assert game.motions.get(status=Motion.Status.BUILDING).owner == presiding
    assert Log.objects.filter(
        game=game,
        text="The suspended motion was made invalid, it has automatically failed.",
    ).exists()


@pytest.mark.django_db
def test_departure_fails_if_the_tribune_proposal_closes_the_senate(
    departure_vote, resolver: FakeRandomResolver
):
    # Arrange
    game, motion, commander, war, legion = departure_vote
    second = game.factions.get(position=2)
    assert _play(game, second, "Propose with Tribune")
    _propose(game, second, _deployment(commander, war, legion))
    resolver.dice_rolls = [18]
    resolver.mortality_chits = [[]]
    resolver.land_casualty_order = [[]]
    resolver.veteran_order = [legion.name]

    # Act
    _resolve_vote(game, passed=True, resolver=resolver)

    # Assert
    motion.refresh_from_db()
    game.refresh_from_db()
    assert motion.status == Motion.Status.INVALIDATED
    assert game.phase != Game.Phase.SENATE


@pytest.mark.django_db
def test_every_queued_tribune_is_heard_before_the_vote_resumes(departure_vote):
    # Arrange
    game, motion, *_ = departure_vote
    _, second, third = game.factions.order_by("position")
    assert _play(game, second, "Propose with Tribune")
    assert _play(game, third, "Propose with Tribune")
    _propose(game, second, _raise_forces())

    # Act
    _resolve_vote(game, passed=False)

    # Assert
    motion.refresh_from_db()
    assert motion.status == Motion.Status.INTERRUPTED
    assert game.motions.get(status=Motion.Status.BUILDING).owner == third


@pytest.mark.django_db
def test_cancelling_the_tribune_resumes_the_vote(departure_vote):
    # Arrange
    game, motion, *_ = departure_vote
    second = game.factions.get(position=2)
    assert _play(game, second, "Propose with Tribune")

    # Act
    cancelled = _play(game, second, "Cancel Tribune")

    # Assert
    assert cancelled
    motion.refresh_from_db()
    assert motion.status == Motion.Status.VOTING
    assert not game.motions.filter(status=Motion.Status.BUILDING).exists()


@pytest.mark.django_db
def test_faction_that_has_voted_only_queues_its_proposal(departure_vote):
    # Arrange
    game, motion, *_ = departure_vote
    presiding = game.factions.get(position=1)
    assert _play(game, presiding, "Vote yea")

    # Act
    played = _play(game, presiding, "Propose with Tribune")

    # Assert
    assert played
    motion.refresh_from_db()
    assert motion.status == Motion.Status.VOTING
    assert game.motions.get(status=Motion.Status.PENDING).owner == presiding


@pytest.mark.django_db
def test_departure_raised_by_a_tribune_cannot_be_suspended(departure_vote):
    # Arrange
    game, motion, *_ = departure_vote
    motion.proposed_via_tribune = True
    motion.save()

    # Act
    played = _play(game, game.factions.get(position=3), "Propose with Tribune")

    # Assert
    assert played
    motion.refresh_from_db()
    assert motion.status == Motion.Status.VOTING


@pytest.mark.django_db
def test_vote_that_keeps_the_presiding_magistrate_in_rome_is_not_suspended(
    departure_vote,
):
    # Arrange
    game, motion, commander, *_ = departure_vote
    commander.remove_title(Senator.Title.PRESIDING_MAGISTRATE)
    commander.save()
    other = game.senators.get(family_name="Fabius")
    other.add_title(Senator.Title.PRESIDING_MAGISTRATE)
    other.save()
    tick(game.id, FakeRandomResolver())

    # Act
    played = _play(game, game.factions.get(position=2), "Propose with Tribune")

    # Assert
    assert played
    motion.refresh_from_db()
    assert motion.status == Motion.Status.VOTING


@pytest.mark.django_db
def test_assassinating_the_commander_while_the_vote_is_suspended(
    departure_vote, resolver: FakeRandomResolver
):
    # Arrange
    game, motion, commander, *_ = departure_vote
    second = game.factions.get(position=2)
    assert _play(game, second, "Propose with Tribune")
    tribune_motion = _propose(game, second, _raise_forces())
    assassin = game.senators.filter(faction=second, alive=True).first()
    # Without cards the commander's faction cannot answer with bodyguards
    game.factions.filter(id=commander.faction_id).update(cards=[])
    resolver.dice_rolls = [6]

    # Act
    result = submit_action(
        game.id,
        second.id,
        "Attempt assassination",
        {"Assassin": assassin.id, "Target": commander.id, "Assassin cards": 0},
        resolver,
    )

    # Assert
    assert result.success
    commander.refresh_from_db()
    tribune_motion.refresh_from_db()
    motion.refresh_from_db()
    assert not commander.alive
    assert tribune_motion.status == Motion.Status.VOTING
    assert motion.status == Motion.Status.INTERRUPTED
    _resolve_vote(game, passed=False)
    motion.refresh_from_db()
    assert motion.status == Motion.Status.INVALIDATED


@pytest.mark.django_db
@pytest.mark.parametrize("submitted", [True, False])
def test_special_major_prosecution_while_the_vote_is_suspended(
    departure_vote, resolver: FakeRandomResolver, submitted: bool
):
    # Arrange
    game, motion, *_ = departure_vote
    second = game.factions.get(position=2)
    assassin = game.senators.get(family_name="Fabius")
    leader = game.senators.get(family_name="Valerius")
    leader.add_title(Senator.Title.FACTION_LEADER)
    leader.save()
    assert _play(game, second, "Propose with Tribune")
    if submitted:
        _propose(game, second, _raise_forces())
    tribune_motion = game.motions.get(proposed_via_tribune=True)
    status_before_trial = tribune_motion.status
    target = game.senators.filter(faction=second, alive=True).first()
    # A failed roll, then an appeal that leaves the vote untouched
    resolver.dice_rolls = [1, 3, 3]
    submit_action(
        game.id,
        assassin.faction_id,
        "Attempt assassination",
        {"Assassin": assassin.id, "Target": target.id, "Assassin cards": 0},
        resolver,
    )
    game.refresh_from_db()
    assert game.sub_phase == Game.SubPhase.SPECIAL_MAJOR_PROSECUTION

    # Act
    _resolve_vote(game, passed=False, resolver=resolver)

    # Assert
    game.refresh_from_db()
    tribune_motion.refresh_from_db()
    motion.refresh_from_db()
    assert game.sub_phase == Game.SubPhase.OTHER_BUSINESS
    assert tribune_motion.status == status_before_trial
    assert motion.status == Motion.Status.INTERRUPTED


@pytest.mark.django_db
def test_motion_needing_a_consent_never_given_is_not_valid(departure_vote):
    # Arrange
    game, _, commander, war, legion = departure_vote
    commander.military = 0
    commander.save()
    war.land_strength = 5
    war.save()
    third = game.factions.get(position=3)
    motion = create_test_motion(
        game,
        owner=third,
        status=Motion.Status.INTERRUPTED,
        measure_type=Measure.Type.DEPLOY_FORCES,
        parameters=_deployment(commander, war, legion)["parameters"],
    )

    # Act
    valid_without_consent = is_motion_valid(motion)
    motion.measures.update(
        consents={str(commander.id): Measure.ConsentStatus.GRANTED}
    )
    valid_with_consent = is_motion_valid(motion)

    # Assert
    assert not valid_without_consent
    assert valid_with_consent
