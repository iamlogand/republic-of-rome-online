import pytest

from rorapp.classes.faction_status_item import FactionStatusItem
from rorapp.classes.random_resolver import FakeRandomResolver
from rorapp.engine import submit_action, tick
from rorapp.models import Faction, Game, Motion, Senator, War


def _senator(game: Game, family_name: str) -> Senator:
    return Senator.objects.get(game=game, family_name=family_name)


def _assassinate(game: Game, assassin: Senator, target: Senator, caught: bool = False):
    game.refresh_from_db()
    game.interrupted_sub_phase = game.sub_phase or ""
    game.sub_phase = Game.SubPhase.ASSASSINATION_RESOLUTION
    game.assassination_roll_result = 5
    game.save()
    assassin.add_status_item(Senator.StatusItem.ASSASSIN)
    if caught:
        assassin.add_status_item(Senator.StatusItem.CAUGHT)
    assassin.save()
    target.add_status_item(Senator.StatusItem.ASSASSINATION_TARGET)
    target.save()


def _military_crisis(game: Game) -> None:
    War.objects.create(
        game=game,
        name="1st Gallic War",
        series_name="Gallic",
        index=0,
        land_strength=20,
        fleet_support=0,
        naval_strength=0,
        disaster_numbers=[13],
        standoff_numbers=[15],
        spoils=20,
        location="Gallia Cisalpina",
        status=War.Status.ACTIVE,
    )


@pytest.fixture
def incoming_consuls_game(senate_consular_election_game: Game) -> Game:
    # Cornelius is the outgoing Rome Consul. Valerius and Claudius are elected.
    game = senate_consular_election_game
    for name in ("Valerius", "Claudius"):
        senator = _senator(game, name)
        senator.add_status_item(Senator.StatusItem.INCOMING_CONSUL)
        senator.save()
    valerius = _senator(game, "Valerius")
    valerius.add_title(Senator.Title.FACTION_LEADER)
    valerius.save()
    return game


@pytest.mark.django_db
@pytest.mark.parametrize(
    "crisis, sub_phase",
    [
        (False, Game.SubPhase.CENSOR_ELECTION),
        (True, Game.SubPhase.DICTATOR_ELECTION),
    ],
)
def test_no_second_consular_election_after_both_incoming_consuls_die(
    incoming_consuls_game: Game,
    resolver: FakeRandomResolver,
    crisis: bool,
    sub_phase: str,
):
    # Arrange
    game = incoming_consuls_game
    if crisis:
        _military_crisis(game)
    # Two prior consuls keep the Censor election open
    for name in ("Fabius", "Furius"):
        senator = _senator(game, name)
        senator.add_title(Senator.Title.PRIOR_CONSUL)
        senator.save()
    _assassinate(
        game, _senator(game, "Valerius"), _senator(game, "Claudius"), caught=True
    )

    # Act
    tick(game.id, resolver)

    # Assert
    game.refresh_from_db()
    assert game.sub_phase == sub_phase
    motion = Motion.objects.get(game=game, status=Motion.Status.BUILDING)
    assert not motion.available_measure_types["elect consuls"]["available"]


@pytest.mark.django_db
def test_outgoing_officials_leave_office_when_both_incoming_consuls_die(
    incoming_consuls_game: Game, resolver: FakeRandomResolver
):
    # Arrange
    game = incoming_consuls_game
    _military_crisis(game)
    dictator = _senator(game, "Fulvius")
    dictator.add_title(Senator.Title.DICTATOR)
    dictator.save()
    master_of_horse = _senator(game, "Furius")
    master_of_horse.add_title(Senator.Title.MASTER_OF_HORSE)
    master_of_horse.save()
    julius = _senator(game, "Julius")
    julius.influence = 20
    julius.save()
    _assassinate(
        game, _senator(game, "Valerius"), _senator(game, "Claudius"), caught=True
    )

    # Act
    tick(game.id, resolver)

    # Assert
    cornelius = _senator(game, "Cornelius")
    dictator.refresh_from_db()
    master_of_horse.refresh_from_db()
    assert cornelius.titles == [Senator.Title.PRIOR_CONSUL.value]
    assert dictator.titles == [Senator.Title.PRIOR_CONSUL.value]
    assert master_of_horse.titles == []
    julius.refresh_from_db()
    assert julius.has_title(Senator.Title.HRAO)
    assert julius.has_title(Senator.Title.PRESIDING_MAGISTRATE)


@pytest.mark.django_db
def test_no_second_consular_election_when_an_incoming_consul_is_executed_after_a_trial(
    incoming_consuls_game: Game, resolver: FakeRandomResolver
):
    # Arrange
    game = incoming_consuls_game
    _military_crisis(game)
    valerius = _senator(game, "Valerius")
    _assassinate(
        game, _senator(game, "Fabius"), _senator(game, "Claudius"), caught=True
    )
    resolver.dice_rolls = [3, 3]
    tick(game.id, resolver)
    game.refresh_from_db()
    assert game.sub_phase == Game.SubPhase.SPECIAL_MAJOR_PROSECUTION
    presiding_faction = _senator(game, "Cornelius").faction
    assert presiding_faction is not None

    # Act
    for faction in Faction.objects.filter(game=game).exclude(id=presiding_faction.id):
        submit_action(
            game.id,
            presiding_faction.id,
            "Call faction to vote",
            {"target_faction_id": faction.id},
            resolver,
        )
        submit_action(game.id, faction.id, "Vote yea", {}, resolver)
    submit_action(game.id, presiding_faction.id, "Vote yea", {}, resolver)

    # Assert
    valerius.refresh_from_db()
    assert not valerius.alive
    game.refresh_from_db()
    assert game.sub_phase == Game.SubPhase.DICTATOR_ELECTION


@pytest.mark.django_db
def test_consular_election_continues_when_no_consuls_were_elected(
    senate_consular_election_game: Game, resolver: FakeRandomResolver
):
    # Arrange
    game = senate_consular_election_game
    _assassinate(game, _senator(game, "Valerius"), _senator(game, "Claudius"))

    # Act
    tick(game.id, resolver)

    # Assert
    game.refresh_from_db()
    assert game.sub_phase == Game.SubPhase.CONSULAR_ELECTION
    assert _senator(game, "Cornelius").has_title(Senator.Title.ROME_CONSUL)


@pytest.mark.django_db
def test_senate_may_elect_dictator_when_both_consuls_die_during_the_appointment(
    basic_game: Game, resolver: FakeRandomResolver
):
    # Arrange
    game = basic_game
    game.phase = Game.Phase.SENATE
    game.sub_phase = Game.SubPhase.DICTATOR_APPOINTMENT
    game.save()
    _military_crisis(game)
    valerius = _senator(game, "Valerius")
    valerius.add_title(Senator.Title.FIELD_CONSUL)
    valerius.add_title(Senator.Title.FACTION_LEADER)
    valerius.save()
    claudius = _senator(game, "Claudius")
    claudius.add_title(Senator.Title.ROME_CONSUL)
    claudius.add_title(Senator.Title.HRAO)
    claudius.add_title(Senator.Title.PRESIDING_MAGISTRATE)
    claudius.save()
    faction = valerius.faction
    assert faction is not None
    submit_action(
        game.id,
        faction.id,
        "Appoint Dictator",
        {"Dictator": _senator(game, "Julius").id},
        resolver,
    )
    valerius.refresh_from_db()
    claudius.refresh_from_db()
    _assassinate(game, valerius, claudius, caught=True)

    # Act
    tick(game.id, resolver)

    # Assert
    game.refresh_from_db()
    assert game.sub_phase == Game.SubPhase.DICTATOR_ELECTION
    faction.refresh_from_db()
    assert not faction.has_status_item(FactionStatusItem.DONE)
    assert not _senator(game, "Julius").has_status_item(
        Senator.StatusItem.SUGGESTED_DICTATOR
    )
