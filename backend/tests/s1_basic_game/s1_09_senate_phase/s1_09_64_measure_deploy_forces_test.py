import pytest
from rorapp.measures.deploy_forces import DeployForcesMeasure
from rorapp.measures.meta.pipeline import execute_motion
from rorapp.models import Campaign, EnemyLeader, Fleet, Game, Legion, Log, Measure, Motion, Senator, War


def _execute_deploy(game: Game, parameters: dict) -> None:
    """Create a passed motion with DEPLOY_FORCES and execute it."""
    faction = game.factions.first()
    assert faction is not None
    motion = Motion.objects.create(
        game=game,
        status=Motion.Status.PASSED,
        turn=game.turn,
        owner=faction,
    )
    Measure.objects.create(
        motion=motion,
        type=Measure.Type.DEPLOY_FORCES,
        parameters=parameters,
    )
    execute_motion(motion)


def _setup_deploy(game: Game):
    rome_consul = Senator.objects.get(game=game, family_name="Cornelius")
    rome_consul.add_title(Senator.Title.ROME_CONSUL)
    rome_consul.add_title(Senator.Title.PRESIDING_MAGISTRATE)
    rome_consul.add_title(Senator.Title.HRAO)
    rome_consul.save()

    field_consul = Senator.objects.get(game=game, family_name="Julius")
    field_consul.add_title(Senator.Title.FIELD_CONSUL)
    field_consul.save()

    legions = [Legion.objects.create(game=game, number=i) for i in range(1, 6)]
    fleets = [Fleet.objects.create(game=game, number=i) for i in range(1, 6)]

    war = War.objects.create(
        game=game,
        name="1st Punic War",
        series_name="Punic",
        index=0,
        land_strength=10,
        fleet_support=5,
        naval_strength=0,
        disaster_numbers=[13],
        standoff_numbers=[11, 14],
        spoils=35,
        location="Sicilia",
        status=War.Status.ACTIVE,
    )
    return rome_consul, field_consul, legions, fleets, war


@pytest.mark.django_db
def test_basic_deployment(senate_game: Game):
    # Arrange
    _, field_consul, legions, fleets, war = _setup_deploy(senate_game)
    parameters = {
        "commander": field_consul.id,
        "war": war.id,
        "legion_ids": [l.id for l in legions],
        "fleet_ids": [f.id for f in fleets],
    }

    # Act
    _execute_deploy(senate_game, parameters)

    # Assert
    field_consul.refresh_from_db()
    assert field_consul.location == "Sicilia"

    campaign = Campaign.objects.get(game=senate_game, war=war)
    assert campaign.commander_id == field_consul.id

    for legion in legions:
        legion.refresh_from_db()
        assert legion.campaign_id == campaign.id
    for fleet in fleets:
        fleet.refresh_from_db()
        assert fleet.campaign_id == campaign.id

    logs = Log.objects.filter(game=senate_game)
    assert any("Julius" in log.text and "departed Rome" in log.text for log in logs)


@pytest.mark.django_db
def test_join_existing_campaign(senate_game: Game):
    # Arrange
    _, field_consul, legions, fleets, war = _setup_deploy(senate_game)
    existing_campaign = Campaign.objects.create(
        game=senate_game, war=war, commander=None
    )
    Legion.objects.create(game=senate_game, number=20, campaign=existing_campaign)
    parameters = {
        "commander": field_consul.id,
        "war": war.id,
        "legion_ids": [legions[0].id],
        "fleet_ids": [],
    }

    # Act
    _execute_deploy(senate_game, parameters)

    # Assert
    existing_campaign.refresh_from_db()
    assert existing_campaign.commander_id == field_consul.id
    assert existing_campaign.recently_deployed is True
    assert Campaign.objects.filter(game=senate_game, war=war).count() == 1


@pytest.mark.django_db
def test_dictator_with_master_of_horse(senate_game: Game):
    # Arrange
    rome_consul, _, legions, fleets, war = _setup_deploy(senate_game)
    dictator = Senator.objects.get(game=senate_game, family_name="Fabius")
    dictator.add_title(Senator.Title.DICTATOR)
    dictator.save()
    master_of_horse = Senator.objects.get(game=senate_game, family_name="Valerius")
    master_of_horse.add_title(Senator.Title.MASTER_OF_HORSE)
    master_of_horse.save()
    parameters = {
        "commander": dictator.id,
        "war": war.id,
        "legion_ids": [legions[0].id],
        "fleet_ids": [],
    }

    # Act
    _execute_deploy(senate_game, parameters)

    # Assert
    dictator.refresh_from_db()
    master_of_horse.refresh_from_db()
    assert dictator.location == "Sicilia"
    assert master_of_horse.location == "Sicilia"

    campaign = Campaign.objects.get(game=senate_game, war=war)
    assert campaign.master_of_horse_id == master_of_horse.id

    logs = Log.objects.filter(game=senate_game)
    assert any(
        "Fabius" in log.text and "Valerius" in log.text and "departed" in log.text
        for log in logs
    )


@pytest.mark.django_db
def test_imminent_war_activation(senate_game: Game):
    # Arrange
    _, field_consul, legions, fleets, _ = _setup_deploy(senate_game)
    war = War.objects.create(
        game=senate_game,
        name="2nd Punic War",
        series_name="Punic",
        index=1,
        land_strength=15,
        fleet_support=5,
        naval_strength=0,
        disaster_numbers=[11],
        standoff_numbers=[13],
        spoils=45,
        location="Sicilia",
        status=War.Status.IMMINENT,
    )
    enemy_leader = EnemyLeader.objects.create(
        game=senate_game,
        name="Hannibal",
        series_name="Punic",
        war_name=None,
        strength=3,
        disaster_number=5,
        standoff_number=3,
        active=False,
    )
    parameters = {
        "commander": field_consul.id,
        "war": war.id,
        "legion_ids": [legions[0].id],
        "fleet_ids": [],
    }

    # Act
    _execute_deploy(senate_game, parameters)

    # Assert
    war.refresh_from_db()
    assert war.status == War.Status.ACTIVE

    enemy_leader.refresh_from_db()
    assert enemy_leader.active is True

    logs = Log.objects.filter(game=senate_game)
    assert any("escalated" in log.text for log in logs)
    assert any("Hannibal" in log.text for log in logs)


@pytest.mark.django_db
def test_presiding_magistrate_departure_closes_senate(senate_game: Game):
    # Arrange
    rome_consul, field_consul, legions, fleets, war = _setup_deploy(senate_game)
    # Field consul must be deployed first before Rome consul can deploy
    field_consul.location = "Sicilia"
    field_consul.save()
    parameters = {
        "commander": rome_consul.id,
        "war": war.id,
        "legion_ids": [legions[0].id],
        "fleet_ids": [],
    }

    # Act
    _execute_deploy(senate_game, parameters)

    # Assert
    senate_game.refresh_from_db()
    assert senate_game.sub_phase == Game.SubPhase.END

    rome_consul.refresh_from_db()
    assert not rome_consul.has_title(Senator.Title.PRESIDING_MAGISTRATE)

    logs = Log.objects.filter(game=senate_game)
    assert any("presiding magistrate" in log.text for log in logs)

    # HRAO should be reassigned since the departing commander was HRAO
    new_hrao = next(
        (
            s
            for s in Senator.objects.filter(game=senate_game, alive=True)
            if s.has_title(Senator.Title.HRAO)
        ),
        None,
    )
    assert new_hrao is not None
    assert new_hrao.id != rome_consul.id
