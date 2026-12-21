import pytest
from rorapp.classes.faction_status_item import FactionStatusItem
from rorapp.classes.random_resolver import FakeRandomResolver
from rorapp.effects.meta.effect_executor import execute_effects_and_manage_actions
from rorapp.measures.elect_consuls import ElectConsulsMeasure
from rorapp.models import Game, Log, Measure, Senator
from tests.helpers import create_test_motion


@pytest.mark.django_db
def test_basic_consul_election(senate_consular_election_game: Game, resolver: FakeRandomResolver):
    # Arrange
    game = senate_consular_election_game
    fabius = Senator.objects.get(game=game, family_name="Fabius")
    julius = Senator.objects.get(game=game, family_name="Julius")
    parameters = {"consul_1": fabius.id, "consul_2": julius.id}
    create_test_motion(
        game,
        votes_yea=15,
        measure_type=Measure.Type.ELECT_CONSULS,
        parameters=parameters,
    )
    for faction in game.factions.all():
        faction.add_status_item(FactionStatusItem.DONE)
        faction.save()

    # Act
    execute_effects_and_manage_actions(game.id, resolver)

    # Assert
    fabius.refresh_from_db()
    julius.refresh_from_db()
    assert fabius.has_status_item(Senator.StatusItem.INCOMING_CONSUL)
    assert julius.has_status_item(Senator.StatusItem.INCOMING_CONSUL)

    logs = Log.objects.filter(game=game)
    assert any(
        "Fabius" in log.text and "Julius" in log.text and "elected" in log.text
        for log in logs
    )


@pytest.mark.django_db
def test_current_consul_in_options_but_unavailable(senate_consular_election_game: Game):
    # Arrange
    game = senate_consular_election_game
    cornelius = Senator.objects.get(game=game, family_name="Cornelius")
    assert cornelius.has_title(Senator.Title.ROME_CONSUL)

    # Act
    from rorapp.game_state.game_state_snapshot import GameStateSnapshot
    from rorapp.game_state.game_state_projection import GameStateProjection

    snapshot = GameStateSnapshot(game.id)
    projection = GameStateProjection(snapshot)
    options = ElectConsulsMeasure.get_options(projection)

    # Assert
    cornelius_option = next((o for o in options["consul_1"] if o["id"] == cornelius.id), None)
    assert cornelius_option is not None
    assert cornelius_option["available"] is False
    assert any("Rome Consul" in r for r in cornelius_option["reasons"])


@pytest.mark.django_db
def test_proconsul_in_options_but_unavailable(senate_consular_election_game: Game):
    # Arrange
    game = senate_consular_election_game
    fabius = Senator.objects.get(game=game, family_name="Fabius")
    fabius.add_title(Senator.Title.PROCONSUL)
    fabius.save()

    # Act
    from rorapp.game_state.game_state_snapshot import GameStateSnapshot
    from rorapp.game_state.game_state_projection import GameStateProjection

    snapshot = GameStateSnapshot(game.id)
    projection = GameStateProjection(snapshot)
    options = ElectConsulsMeasure.get_options(projection)

    # Assert
    fabius_option = next((o for o in options["consul_1"] if o["id"] == fabius.id), None)
    assert fabius_option is not None
    assert fabius_option["available"] is False
    assert any("Proconsul" in r for r in fabius_option["reasons"])


@pytest.mark.django_db
def test_validate_same_senator_both_slots(senate_consular_election_game: Game):
    # Arrange
    game = senate_consular_election_game
    fabius = Senator.objects.get(game=game, family_name="Fabius")

    from rorapp.game_state.game_state_snapshot import GameStateSnapshot
    from rorapp.game_state.game_state_projection import GameStateProjection

    snapshot = GameStateSnapshot(game.id)
    projection = GameStateProjection(snapshot)
    parameters = {"consul_1": fabius.id, "consul_2": fabius.id}

    # Act
    errors = ElectConsulsMeasure.validate(projection, parameters)

    # Assert
    assert any("different" in e for e in errors)


@pytest.mark.django_db
def test_validate_missing_consul(senate_consular_election_game: Game):
    # Arrange
    game = senate_consular_election_game
    fabius = Senator.objects.get(game=game, family_name="Fabius")

    from rorapp.game_state.game_state_snapshot import GameStateSnapshot
    from rorapp.game_state.game_state_projection import GameStateProjection

    snapshot = GameStateSnapshot(game.id)
    projection = GameStateProjection(snapshot)

    # Act
    errors = ElectConsulsMeasure.validate(projection, {"consul_1": fabius.id, "consul_2": None})

    # Assert
    assert any("Second consul" in e for e in errors)


@pytest.mark.django_db
def test_sanitize_removes_invalid_senator(senate_consular_election_game: Game):
    # Arrange
    game = senate_consular_election_game
    fabius = Senator.objects.get(game=game, family_name="Fabius")

    from rorapp.game_state.game_state_snapshot import GameStateSnapshot
    from rorapp.game_state.game_state_projection import GameStateProjection

    snapshot = GameStateSnapshot(game.id)
    projection = GameStateProjection(snapshot)
    options = ElectConsulsMeasure.get_options(projection)
    parameters = {"consul_1": fabius.id, "consul_2": 99999}

    # Act
    sanitized = ElectConsulsMeasure.sanitize(options, parameters)

    # Assert
    assert sanitized["consul_1"] == fabius.id
    assert sanitized["consul_2"] is None


@pytest.mark.django_db
def test_is_available(senate_consular_election_game: Game):
    # Arrange
    game = senate_consular_election_game

    from rorapp.game_state.game_state_snapshot import GameStateSnapshot
    from rorapp.game_state.game_state_projection import GameStateProjection

    snapshot = GameStateSnapshot(game.id)
    projection = GameStateProjection(snapshot)

    # Act
    available, reasons = ElectConsulsMeasure.is_available(projection)

    # Assert
    assert available is True
    assert reasons == []


@pytest.mark.django_db
def test_not_available_when_too_few_candidates(senate_consular_election_game: Game):
    # Arrange
    game = senate_consular_election_game
    # Kill all but one non-consul senator
    senators = list(Senator.objects.filter(game=game, alive=True))
    for senator in senators:
        if not senator.has_title(Senator.Title.ROME_CONSUL):
            senator.alive = False
            senator.save()
    # Revive just one
    fabius = Senator.objects.get(game=game, family_name="Fabius")
    fabius.alive = True
    fabius.save()

    from rorapp.game_state.game_state_snapshot import GameStateSnapshot
    from rorapp.game_state.game_state_projection import GameStateProjection

    snapshot = GameStateSnapshot(game.id)
    projection = GameStateProjection(snapshot)

    # Act
    available, reasons = ElectConsulsMeasure.is_available(projection)

    # Assert
    assert available is False
    assert any("Not enough" in r for r in reasons)
