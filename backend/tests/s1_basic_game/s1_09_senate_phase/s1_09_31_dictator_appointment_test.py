import pytest
from rorapp.actions.appoint_dictator import AppointDictatorAction
from rorapp.actions.change_appointed_dictator import ChangeAppointedDictatorAction
from rorapp.actions.skip_dictator_appointment import SkipDictatorAppointmentAction
from rorapp.classes.random_resolver import FakeRandomResolver
from rorapp.effects.meta.effect_executor import execute_effects_and_manage_actions
from rorapp.helpers.dictator_appointment import appoint_dictator
from rorapp.helpers.kill_senator import CauseOfDeath, kill_senator
from rorapp.helpers.resume_interrupted_sub_phase import resume_interrupted_sub_phase
from rorapp.helpers.transfer_power_consuls import transfer_power_consuls
from rorapp.models import Game, Log, Senator, War


def _make_active_war(game: Game, name: str, land: int = 5, naval: int = 0) -> War:
    return War.objects.create(
        game=game,
        name=name,
        series_name=name,
        index=0,
        land_strength=land,
        fleet_support=0,
        naval_strength=naval,
        disaster_numbers=[13],
        standoff_numbers=[15],
        spoils=20,
        location="Somewhere",
        status=War.Status.ACTIVE,
    )


def _setup_appointment_game(game: Game) -> Game:
    game.phase = Game.Phase.SENATE
    game.sub_phase = Game.SubPhase.DICTATOR_APPOINTMENT
    game.save()
    cornelius = Senator.objects.get(game=game, family_name="Cornelius")
    cornelius.add_title(Senator.Title.ROME_CONSUL)
    cornelius.add_title(Senator.Title.PRESIDING_MAGISTRATE)
    cornelius.add_title(Senator.Title.HRAO)
    cornelius.save()
    return game


@pytest.mark.django_db
def test_censor_title_removed_when_consuls_enter_office(
    basic_game: Game, resolver: FakeRandomResolver
):
    # Arrange
    game = basic_game
    cornelius = Senator.objects.get(game=game, family_name="Cornelius")
    claudius = Senator.objects.get(game=game, family_name="Claudius")
    julius = Senator.objects.get(game=game, family_name="Julius")
    julius.add_title(Senator.Title.CENSOR)
    julius.save()

    # Act
    transfer_power_consuls(game.id, cornelius.id, claudius.id)

    # Assert
    julius.refresh_from_db()
    assert not julius.has_title(Senator.Title.CENSOR)


@pytest.mark.django_db
def test_military_crisis_triggers_dictator_appointment_subphase(
    basic_game: Game, resolver: FakeRandomResolver
):
    # Arrange
    game = basic_game
    for i in range(1, 4):
        _make_active_war(game, f"War {i}")
    cornelius = Senator.objects.get(game=game, family_name="Cornelius")
    claudius = Senator.objects.get(game=game, family_name="Claudius")

    # Act
    transfer_power_consuls(game.id, cornelius.id, claudius.id)

    # Assert
    game.refresh_from_db()
    assert game.sub_phase == Game.SubPhase.DICTATOR_APPOINTMENT


@pytest.mark.django_db
def test_no_military_crisis_skips_dictator_appointment(
    basic_game: Game, resolver: FakeRandomResolver
):
    # Arrange
    game = basic_game
    _make_active_war(game, "Small War", land=5, naval=0)
    cornelius = Senator.objects.get(game=game, family_name="Cornelius")
    claudius = Senator.objects.get(game=game, family_name="Claudius")

    # Act
    transfer_power_consuls(game.id, cornelius.id, claudius.id)

    # Assert
    game.refresh_from_db()
    assert game.sub_phase == Game.SubPhase.CENSOR_ELECTION


@pytest.mark.django_db
def test_military_crisis_single_war_strength_20(
    basic_game: Game, resolver: FakeRandomResolver
):
    # Arrange
    game = basic_game
    _make_active_war(game, "Massive War", land=15, naval=5)
    cornelius = Senator.objects.get(game=game, family_name="Cornelius")
    claudius = Senator.objects.get(game=game, family_name="Claudius")

    # Act
    transfer_power_consuls(game.id, cornelius.id, claudius.id)

    # Assert
    game.refresh_from_db()
    assert game.sub_phase == Game.SubPhase.DICTATOR_APPOINTMENT


@pytest.mark.django_db
def test_both_consuls_same_faction_appoints_dictator_immediately(
    basic_game: Game, resolver: FakeRandomResolver
):
    # Arrange
    game = _setup_appointment_game(basic_game)
    fabius = Senator.objects.get(game=game, family_name="Fabius")
    fabius.add_title(Senator.Title.FIELD_CONSUL)
    fabius.save()
    julius = Senator.objects.get(game=game, family_name="Julius")
    cornelius = Senator.objects.get(game=game, family_name="Cornelius")
    faction_0 = cornelius.faction
    assert faction_0 is not None

    # Act
    AppointDictatorAction().execute(
        game.id, faction_0.id, {"Dictator": julius.id}, resolver
    )
    execute_effects_and_manage_actions(game.id, resolver)

    # Assert
    julius.refresh_from_db()
    assert julius.has_title(Senator.Title.DICTATOR)


@pytest.mark.django_db
def test_both_consul_factions_agree_appoints_dictator(
    basic_game: Game, resolver: FakeRandomResolver
):
    # Arrange
    game = _setup_appointment_game(basic_game)
    claudius = Senator.objects.get(game=game, family_name="Claudius")
    claudius.add_title(Senator.Title.FIELD_CONSUL)
    claudius.save()
    valerius = Senator.objects.get(game=game, family_name="Valerius")
    cornelius = Senator.objects.get(game=game, family_name="Cornelius")
    faction_0 = cornelius.faction
    faction_1 = claudius.faction
    assert faction_0 is not None
    assert faction_1 is not None

    # Act
    AppointDictatorAction().execute(
        game.id, faction_0.id, {"Dictator": valerius.id}, resolver
    )
    AppointDictatorAction().execute(
        game.id, faction_1.id, {"Dictator": valerius.id}, resolver
    )

    # Assert
    valerius.refresh_from_db()
    assert valerius.has_title(Senator.Title.DICTATOR)


@pytest.mark.django_db
def test_replacement_dictator_requires_agreement_after_suggested_candidate_dies(
    basic_game: Game, resolver: FakeRandomResolver
):
    # Arrange
    game = _setup_appointment_game(basic_game)
    claudius = Senator.objects.get(game=game, family_name="Claudius")
    claudius.add_title(Senator.Title.FIELD_CONSUL)
    claudius.save()
    valerius = Senator.objects.get(game=game, family_name="Valerius")
    julius = Senator.objects.get(game=game, family_name="Julius")
    cornelius = Senator.objects.get(game=game, family_name="Cornelius")
    faction_0 = cornelius.faction
    faction_1 = claudius.faction
    assert faction_0 is not None
    assert faction_1 is not None
    AppointDictatorAction().execute(
        game.id, faction_0.id, {"Dictator": valerius.id}, resolver
    )
    execute_effects_and_manage_actions(game.id, resolver)
    game.refresh_from_db()
    game.interrupted_sub_phase = Game.SubPhase.DICTATOR_APPOINTMENT
    game.sub_phase = Game.SubPhase.ASSASSINATION_RESOLUTION
    game.save()
    kill_senator(valerius, CauseOfDeath.ASSASSINATION)

    # Act
    resume_interrupted_sub_phase(game.id)
    AppointDictatorAction().execute(
        game.id, faction_1.id, {"Dictator": julius.id}, resolver
    )
    execute_effects_and_manage_actions(game.id, resolver)

    # Assert
    julius.refresh_from_db()
    assert not julius.has_title(Senator.Title.DICTATOR)


@pytest.mark.django_db
def test_consul_agreement_survives_assassination_of_another_senator(
    basic_game: Game, resolver: FakeRandomResolver
):
    # Arrange
    game = _setup_appointment_game(basic_game)
    claudius = Senator.objects.get(game=game, family_name="Claudius")
    claudius.add_title(Senator.Title.FIELD_CONSUL)
    claudius.save()
    valerius = Senator.objects.get(game=game, family_name="Valerius")
    julius = Senator.objects.get(game=game, family_name="Julius")
    cornelius = Senator.objects.get(game=game, family_name="Cornelius")
    faction_0 = cornelius.faction
    faction_1 = claudius.faction
    assert faction_0 is not None
    assert faction_1 is not None
    AppointDictatorAction().execute(
        game.id, faction_0.id, {"Dictator": valerius.id}, resolver
    )
    execute_effects_and_manage_actions(game.id, resolver)
    game.refresh_from_db()
    game.interrupted_sub_phase = Game.SubPhase.DICTATOR_APPOINTMENT
    game.sub_phase = Game.SubPhase.ASSASSINATION_RESOLUTION
    game.save()
    kill_senator(julius, CauseOfDeath.ASSASSINATION)

    # Act
    resume_interrupted_sub_phase(game.id)
    AppointDictatorAction().execute(
        game.id, faction_1.id, {"Dictator": valerius.id}, resolver
    )
    execute_effects_and_manage_actions(game.id, resolver)

    # Assert
    valerius.refresh_from_db()
    assert valerius.has_title(Senator.Title.DICTATOR)


@pytest.mark.django_db
def test_consul_factions_disagree_moves_to_election(
    basic_game: Game, resolver: FakeRandomResolver
):
    # Arrange
    game = _setup_appointment_game(basic_game)
    claudius = Senator.objects.get(game=game, family_name="Claudius")
    claudius.add_title(Senator.Title.FIELD_CONSUL)
    claudius.save()
    valerius = Senator.objects.get(game=game, family_name="Valerius")
    julius = Senator.objects.get(game=game, family_name="Julius")
    cornelius = Senator.objects.get(game=game, family_name="Cornelius")
    faction_0 = cornelius.faction
    faction_1 = claudius.faction
    assert faction_0 is not None
    assert faction_1 is not None

    # Act
    AppointDictatorAction().execute(
        game.id, faction_0.id, {"Dictator": valerius.id}, resolver
    )
    AppointDictatorAction().execute(
        game.id, faction_1.id, {"Dictator": julius.id}, resolver
    )

    # Assert
    game.refresh_from_db()
    assert game.sub_phase == Game.SubPhase.DICTATOR_ELECTION


@pytest.mark.django_db
def test_consul_faction_skips_moves_to_election(
    basic_game: Game, resolver: FakeRandomResolver
):
    # Arrange
    game = _setup_appointment_game(basic_game)
    claudius = Senator.objects.get(game=game, family_name="Claudius")
    claudius.add_title(Senator.Title.FIELD_CONSUL)
    claudius.save()
    valerius = Senator.objects.get(game=game, family_name="Valerius")
    cornelius = Senator.objects.get(game=game, family_name="Cornelius")
    faction_0 = cornelius.faction
    faction_1 = claudius.faction
    assert faction_0 is not None
    assert faction_1 is not None

    # Act
    AppointDictatorAction().execute(
        game.id, faction_0.id, {"Dictator": valerius.id}, resolver
    )
    SkipDictatorAppointmentAction().execute(game.id, faction_1.id, {}, resolver)
    execute_effects_and_manage_actions(game.id, resolver)

    # Assert
    game.refresh_from_db()
    assert game.sub_phase == Game.SubPhase.DICTATOR_ELECTION


@pytest.mark.django_db
def test_dictator_gains_7_influence(basic_game: Game, resolver: FakeRandomResolver):
    # Arrange
    game = basic_game
    game.phase = Game.Phase.SENATE
    game.sub_phase = Game.SubPhase.DICTATOR_APPOINTMENT
    game.save()
    cornelius = Senator.objects.get(game=game, family_name="Cornelius")
    cornelius.add_title(Senator.Title.ROME_CONSUL)
    cornelius.add_title(Senator.Title.HRAO)
    cornelius.add_title(Senator.Title.PRESIDING_MAGISTRATE)
    cornelius.save()
    julius = Senator.objects.get(game=game, family_name="Julius")
    initial_influence = julius.influence

    # Act
    appoint_dictator(game.id, julius.id)

    # Assert
    julius.refresh_from_db()
    assert julius.influence == initial_influence + 7


@pytest.mark.django_db
def test_dictator_becomes_presiding_magistrate(
    basic_game: Game, resolver: FakeRandomResolver
):
    # Arrange
    game = basic_game
    game.phase = Game.Phase.SENATE
    game.sub_phase = Game.SubPhase.DICTATOR_APPOINTMENT
    game.save()
    cornelius = Senator.objects.get(game=game, family_name="Cornelius")
    cornelius.add_title(Senator.Title.ROME_CONSUL)
    cornelius.add_title(Senator.Title.HRAO)
    cornelius.add_title(Senator.Title.PRESIDING_MAGISTRATE)
    cornelius.save()
    julius = Senator.objects.get(game=game, family_name="Julius")

    # Act
    appoint_dictator(game.id, julius.id)

    # Assert
    julius.refresh_from_db()
    assert julius.has_title(Senator.Title.PRESIDING_MAGISTRATE)
    cornelius.refresh_from_db()
    assert not cornelius.has_title(Senator.Title.PRESIDING_MAGISTRATE)


@pytest.mark.django_db
def test_nomination_log_uses_senator_name_when_sole_consul_in_faction(
    basic_game: Game, resolver: FakeRandomResolver
):
    # Arrange
    game = _setup_appointment_game(basic_game)
    claudius = Senator.objects.get(game=game, family_name="Claudius")
    claudius.add_title(Senator.Title.FIELD_CONSUL)
    claudius.save()
    julius = Senator.objects.get(game=game, family_name="Julius")
    cornelius = Senator.objects.get(game=game, family_name="Cornelius")
    faction_0 = cornelius.faction
    assert faction_0 is not None

    # Act
    AppointDictatorAction().execute(
        game.id, faction_0.id, {"Dictator": julius.id}, resolver
    )

    # Assert
    logs = Log.objects.filter(game=game)
    assert any("Cornelius nominated Julius as Dictator." in log.text for log in logs)


@pytest.mark.django_db
def test_nomination_log_uses_both_senator_names_when_multiple_consuls_in_faction(
    basic_game: Game, resolver: FakeRandomResolver
):
    # Arrange
    game = _setup_appointment_game(basic_game)
    fabius = Senator.objects.get(game=game, family_name="Fabius")
    fabius.add_title(Senator.Title.FIELD_CONSUL)
    fabius.save()
    julius = Senator.objects.get(game=game, family_name="Julius")
    cornelius = Senator.objects.get(game=game, family_name="Cornelius")
    faction_0 = cornelius.faction
    assert faction_0 is not None
    assert fabius.faction_id == faction_0.id

    # Act
    AppointDictatorAction().execute(
        game.id, faction_0.id, {"Dictator": julius.id}, resolver
    )

    # Assert
    logs = Log.objects.filter(game=game)
    assert any(
        "Cornelius and Fabius nominated Julius as Dictator." in log.text for log in logs
    )


@pytest.mark.django_db
def test_appoint_dictator_accepts_string_senator_id(
    basic_game: Game, resolver: FakeRandomResolver
):
    # Arrange
    game = _setup_appointment_game(basic_game)
    fabius = Senator.objects.get(game=game, family_name="Fabius")
    fabius.add_title(Senator.Title.FIELD_CONSUL)
    fabius.save()
    julius = Senator.objects.get(game=game, family_name="Julius")
    cornelius = Senator.objects.get(game=game, family_name="Cornelius")
    faction_0 = cornelius.faction
    assert faction_0 is not None

    # Act
    AppointDictatorAction().execute(
        game.id, faction_0.id, {"Dictator": str(julius.id)}, resolver
    )

    # Assert
    julius.refresh_from_db()
    assert julius.has_status_item(Senator.StatusItem.SUGGESTED_DICTATOR)


@pytest.mark.django_db
def test_change_appointed_dictator_same_nominee_does_not_appoint(
    basic_game: Game, resolver: FakeRandomResolver
):
    # Arrange
    game = _setup_appointment_game(basic_game)
    claudius = Senator.objects.get(game=game, family_name="Claudius")
    claudius.add_title(Senator.Title.FIELD_CONSUL)
    claudius.save()
    valerius = Senator.objects.get(game=game, family_name="Valerius")
    cornelius = Senator.objects.get(game=game, family_name="Cornelius")
    faction_0 = cornelius.faction
    faction_1 = claudius.faction
    assert faction_0 is not None
    assert faction_1 is not None
    AppointDictatorAction().execute(
        game.id, faction_0.id, {"Dictator": valerius.id}, resolver
    )

    # Act
    ChangeAppointedDictatorAction().execute(
        game.id, faction_0.id, {"Dictator": valerius.id}, resolver
    )
    execute_effects_and_manage_actions(game.id, resolver)

    # Assert
    valerius.refresh_from_db()
    assert not valerius.has_title(Senator.Title.DICTATOR)
    assert valerius.has_status_item(Senator.StatusItem.SUGGESTED_DICTATOR)
