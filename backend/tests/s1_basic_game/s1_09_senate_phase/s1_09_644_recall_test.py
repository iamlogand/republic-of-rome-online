from typing import List

import pytest

from rorapp.classes.random_resolver import FakeRandomResolver
from rorapp.engine import run_measure_pipeline, tick
from rorapp.game_state.game_state_projection import GameStateProjection
from rorapp.game_state.game_state_snapshot import GameStateSnapshot
from rorapp.helpers.cold.minimum_force import insufficient_fleet_support
from rorapp.measures.meta.measure_validate_reasons import (
    INVALID_CAMPAIGN,
    legion_not_available,
)
from rorapp.measures.recall_forces import RecallForcesMeasure
from rorapp.measures.replace_proconsul import ReplaceProconsulMeasure
from rorapp.models import (
    AvailableAction,
    Campaign,
    Fleet,
    Game,
    Legion,
    Log,
    Measure,
    Motion,
    Senator,
    War,
)
from tests.helpers import complete_voting, create_test_motion


def _setup_pass_recall_proposal(game: Game, proconsul: Senator, campaign: Campaign, war: War, legions: List[Legion]):
    game.refresh_from_db()
    create_test_motion(
        game,
        votes_yea=15,
        measure_type=Measure.Type.RECALL_FORCES,
        parameters={
            "campaign": campaign.id,
            "legion_ids": [l.id for l in legions],
            "fleet_ids": [],
            "recall_commander": True,
        },
    )
    complete_voting(game)
    tick(game.id, FakeRandomResolver())


def _setup_replace(game: Game):
    proconsul = Senator.objects.get(game=game, family_name="Julius")
    proconsul.add_title(Senator.Title.PROCONSUL)
    proconsul.location = "Sicilia"
    proconsul.save()

    field_consul = Senator.objects.get(game=game, family_name="Fabius")
    field_consul.add_title(Senator.Title.FIELD_CONSUL)
    field_consul.location = "Rome"
    field_consul.save()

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
    return proconsul, field_consul, war


def _setup_campaign_forces(game: Game, campaign: Campaign):
    for number in range(1, 11):
        Legion.objects.create(game=game, number=number, campaign=campaign)
    for number in range(1, 6):
        Fleet.objects.create(game=game, number=number, campaign=campaign)


def _setup_pass_replace_proposal(
    game: Game, proconsul: Senator, field_consul: Senator, war: War
) -> Campaign:
    campaign = Campaign.objects.create(
        game=game,
        commander=proconsul,
        war=war,
        recently_deployed=False,
    )
    _setup_campaign_forces(game, campaign)
    game.refresh_from_db()
    create_test_motion(
        game,
        votes_yea=15,
        measure_type=Measure.Type.REPLACE_PROCONSUL,
        parameters={
            "campaign": campaign.id,
            "new_commander": field_consul.id,
        },
    )
    complete_voting(game)
    resolver = FakeRandomResolver()
    tick(game.id, resolver)
    return campaign


@pytest.mark.django_db
def test_voted_recall_returns_proconsul_without_units_to_rome(
    proconsul_campaign: Game, resolver: FakeRandomResolver
):
    # Arrange
    game = proconsul_campaign
    campaign = Campaign.objects.get(game=game)
    proconsul = Senator.objects.get(game=game, family_name="Julius")
    create_test_motion(
        game,
        votes_yea=15,
        measure_type=Measure.Type.RECALL_FORCES,
        parameters={
            "campaign": campaign.id,
            "legion_ids": [],
            "fleet_ids": [],
            "recall_commander": True,
        },
    )
    complete_voting(game)

    # Act
    tick(game.id, resolver)

    # Assert
    proconsul.refresh_from_db()
    assert proconsul.location == "Rome"
    assert not proconsul.has_title(Senator.Title.PROCONSUL)
    assert not Campaign.objects.filter(id=campaign.id, dissolved=False).exists()
    assert Log.objects.filter(
        game=game, text=f"{proconsul.display_name} returned to Rome."
    ).exists()


@pytest.mark.django_db
def test_recently_deployed_campaign_cannot_be_recalled(proconsul_campaign: Game):
    # Arrange
    game = proconsul_campaign
    proconsul = Senator.objects.get(game=game, family_name="Julius")
    war = War.objects.get(game=game, name="1st Punic War")

    legions = [Legion.objects.create(game=game, number=i) for i in range(1, 6)]
    campaign = Campaign.objects.get(game=game)
    campaign.recently_deployed = True
    campaign.save()
    for legion in legions:
        legion.campaign = campaign
        legion.save()

    # Act
    _setup_pass_recall_proposal(game, proconsul, campaign, war, legions)

    # Assert
    campaign.refresh_from_db()
    assert campaign.commander_id == proconsul.id


@pytest.mark.django_db
def test_recently_reinforced_campaign_cannot_be_recalled(proconsul_campaign: Game):
    # Arrange
    game = proconsul_campaign
    proconsul = Senator.objects.get(game=game, family_name="Julius")
    war = War.objects.get(game=game, name="1st Punic War")

    legions = [Legion.objects.create(game=game, number=i) for i in range(1, 6)]
    campaign = Campaign.objects.get(game=game)
    campaign.recently_reinforced = True
    campaign.save()
    for legion in legions:
        legion.campaign = campaign
        legion.save()

    # Act
    _setup_pass_recall_proposal(game, proconsul, campaign, war, legions)

    # Assert
    campaign.refresh_from_db()
    assert campaign.commander_id == proconsul.id


@pytest.mark.django_db
def test_new_commander_takes_over_campaign(senate_game: Game):
    # Arrange
    game = senate_game
    proconsul, field_consul, war = _setup_replace(game)

    # Act
    campaign = _setup_pass_replace_proposal(game, proconsul, field_consul, war)

    # Assert
    campaign.refresh_from_db()
    assert campaign.commander_id == field_consul.id


@pytest.mark.django_db
def test_senate_ends_when_presiding_magistrate_replaces_proconsul(proconsul_campaign: Game):
    # Arrange
    game = proconsul_campaign
    campaign = Campaign.objects.get(game=game)
    proconsul = Senator.objects.get(game=game, family_name="Julius")
    proconsul.add_title(Senator.Title.PRIOR_CONSUL)
    proconsul.save()
    presiding_magistrate = Senator.objects.get(game=game, family_name="Cornelius")
    _setup_campaign_forces(game, campaign)
    create_test_motion(
        game,
        votes_yea=15,
        measure_type=Measure.Type.REPLACE_PROCONSUL,
        parameters={
            "campaign": campaign.id,
            "new_commander": presiding_magistrate.id,
        },
    )
    complete_voting(game)
    resolver = FakeRandomResolver()
    resolver.dice_rolls = [18]

    # Act
    tick(game.id, resolver)

    # Assert
    game.refresh_from_db()
    presiding_magistrate.refresh_from_db()
    assert game.phase != Game.Phase.SENATE
    assert not presiding_magistrate.has_title(Senator.Title.PRESIDING_MAGISTRATE)


@pytest.mark.django_db
def test_replaced_proconsul_returns_to_rome(senate_game: Game):
    # Arrange
    game = senate_game
    proconsul, field_consul, war = _setup_replace(game)

    # Act
    _setup_pass_replace_proposal(game, proconsul, field_consul, war)

    # Assert
    proconsul.refresh_from_db()
    assert proconsul.location == "Rome"
    assert not proconsul.has_title(Senator.Title.PROCONSUL)


@pytest.mark.django_db
def test_recently_deployed_proconsul_cannot_be_replaced(senate_game: Game):
    # Arrange
    game = senate_game
    proconsul, field_consul, war = _setup_replace(game)

    campaign = Campaign.objects.create(
        game=game, commander=proconsul, war=war, recently_deployed=True
    )
    _setup_campaign_forces(game, campaign)

    # Act
    errors = ReplaceProconsulMeasure.validate(
        GameStateProjection(GameStateSnapshot(game.id)),
        {"campaign": campaign.id, "new_commander": field_consul.id},
    )

    # Assert
    assert INVALID_CAMPAIGN in errors
    campaign.refresh_from_db()
    assert campaign.commander_id == proconsul.id


@pytest.mark.django_db
def test_recently_reinforced_proconsul_cannot_be_replaced(senate_game: Game):
    # Arrange
    game = senate_game
    proconsul, field_consul, war = _setup_replace(game)

    campaign = Campaign.objects.create(
        game=game,
        commander=proconsul,
        war=war,
        recently_deployed=False,
        recently_reinforced=True,
    )
    _setup_campaign_forces(game, campaign)

    # Act
    errors = ReplaceProconsulMeasure.validate(
        GameStateProjection(GameStateSnapshot(game.id)),
        {"campaign": campaign.id, "new_commander": field_consul.id},
    )

    # Assert
    assert INVALID_CAMPAIGN in errors
    campaign.refresh_from_db()
    assert campaign.commander_id == proconsul.id


@pytest.mark.django_db
def test_replace_proconsul_not_available_when_commander_is_not_proconsul(senate_game: Game):
    # Arrange
    game = senate_game
    field_consul = Senator.objects.get(game=game, family_name="Fabius")
    field_consul.add_title(Senator.Title.FIELD_CONSUL)
    field_consul.location = "Sicilia"
    field_consul.save()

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
    Campaign.objects.create(
        game=game,
        commander=field_consul,
        war=war,
        recently_deployed=False,
        recently_reinforced=False,
    )

    # Act
    tick(game.id)

    # Assert
    action_names = [a.base_name for a in AvailableAction.objects.filter(game=game)]
    assert "Propose replacing proconsul" not in action_names


@pytest.mark.django_db
def test_fleet_only_proconsul_cannot_be_left_without_fleets(
    proconsul_campaign: Game,
):
    # Arrange
    game = proconsul_campaign
    campaign = Campaign.objects.get(game=game)
    war = campaign.war
    war.naval_strength = 10
    war.save()
    fleet = Fleet.objects.create(
        game=game, number=1, campaign=campaign, recently_raised=False
    )

    projection = GameStateProjection(GameStateSnapshot(game.id))

    # Act
    errors = RecallForcesMeasure.validate(
        projection,
        {
            "campaign": campaign.id,
            "recall_commander": False,
            "legion_ids": [],
            "fleet_ids": [fleet.id],
        },
    )

    # Assert
    assert len(errors) > 0


@pytest.mark.django_db
def test_empty_recall_selection_only_accepts_commander_without_units(
    proconsul_campaign: Game,
):
    # Arrange
    game = proconsul_campaign
    campaign = Campaign.objects.get(game=game)
    Legion.objects.create(
        game=game, number=1, campaign=campaign, recently_raised=False
    )

    projection = GameStateProjection(GameStateSnapshot(game.id))

    # Act
    errors = RecallForcesMeasure.validate(
        projection,
        {
            "campaign": campaign.id,
            "recall_commander": False,
            "legion_ids": [],
            "fleet_ids": [],
        },
    )

    # Assert
    assert len(errors) > 0


@pytest.mark.django_db
def test_commanderless_land_force_can_be_partially_recalled(
    proconsul_campaign: Game,
):
    # Arrange
    game = proconsul_campaign
    war = War.objects.get(game=game, name="1st Punic War")
    war.fleet_support = 0
    war.save()
    commanderless_campaign = Campaign.objects.create(
        game=game, war=war, commander=None, recently_deployed=False, recently_reinforced=False
    )
    legions = [
        Legion.objects.create(
            game=game, number=i, campaign=commanderless_campaign, recently_raised=False
        )
        for i in range(1, 6)
    ]
    projection = GameStateProjection(GameStateSnapshot(game.id))

    # Act
    errors = RecallForcesMeasure.validate(
        projection,
        {
            "campaign": commanderless_campaign.id,
            "recall_commander": False,
            "legion_ids": [legions[0].id, legions[1].id],
            "fleet_ids": [],
        },
    )

    # Assert
    assert len(errors) == 0


@pytest.mark.django_db
def test_replacement_requests_consent_only_below_minimum_force(
    proconsul_campaign: Game,
):
    # Arrange
    game = proconsul_campaign
    campaign = Campaign.objects.get(game=game)
    war = campaign.war
    war.fleet_support = 0
    war.save()
    legions = [
        Legion.objects.create(
            game=game, number=i, campaign=campaign, recently_raised=False
        )
        for i in range(1, 16)
    ]
    assert campaign.commander is not None
    assert campaign.commander.faction_id is not None
    faction = game.factions.exclude(id=campaign.commander.faction_id).first()
    assert faction is not None
    motion = Motion.objects.create(
        game=game,
        status=Motion.Status.BUILDING,
        turn=game.turn,
        owner=faction,
    )
    Measure.objects.create(
        motion=motion,
        type=Measure.Type.RECALL_FORCES,
        parameters={
            "campaign": campaign.id,
            "recall_commander": False,
            "legion_ids": [legions[0].id],
            "fleet_ids": [],
        },
    )

    # Act
    run_measure_pipeline(motion)

    # Assert
    measure = motion.measures.first()
    assert measure is not None
    assert not GameStateSnapshot(motion.game_id).consent_requirements[measure.id]


@pytest.mark.django_db
def test_recall_below_minimum_requests_consent(
    proconsul_campaign: Game,
):
    # Arrange
    game = proconsul_campaign
    campaign = Campaign.objects.get(game=game)
    war = campaign.war
    war.fleet_support = 0
    war.save()
    legions = [
        Legion.objects.create(
            game=game, number=i, campaign=campaign, recently_raised=False
        )
        for i in range(1, 6)
    ]
    assert campaign.commander is not None
    assert campaign.commander.faction_id is not None
    faction = game.factions.exclude(id=campaign.commander.faction_id).first()
    assert faction is not None
    motion = Motion.objects.create(
        game=game,
        status=Motion.Status.BUILDING,
        turn=game.turn,
        owner=faction,
    )
    Measure.objects.create(
        motion=motion,
        type=Measure.Type.RECALL_FORCES,
        parameters={
            "campaign": campaign.id,
            "recall_commander": False,
            "legion_ids": [legions[0].id, legions[1].id, legions[2].id],
            "fleet_ids": [],
        },
    )

    # Act
    run_measure_pipeline(motion)

    # Assert
    measure = motion.measures.first()
    assert measure is not None
    proconsul = Senator.objects.get(game=game, family_name="Julius")
    assert GameStateSnapshot(motion.game_id).consent_requirements[measure.id] == (proconsul.id,)


@pytest.mark.django_db
def test_replacement_rejects_missing_fleet_support(proconsul_campaign: Game):
    # Arrange
    game = proconsul_campaign
    campaign = Campaign.objects.get(game=game)
    # War needs fleet support (fleet_support=5 by default) but no fleets are assigned
    legions = [
        Legion.objects.create(
            game=game, number=i, campaign=campaign, recently_raised=False
        )
        for i in range(1, 6)
    ]
    projection = GameStateProjection(GameStateSnapshot(game.id))

    # Act
    errors = RecallForcesMeasure.validate(
        projection,
        {
            "campaign": campaign.id,
            "recall_commander": False,
            "legion_ids": [legions[0].id],
            "fleet_ids": [],
        },
    )

    # Assert
    assert len(errors) > 0


@pytest.mark.django_db
def test_additional_forces_join_campaign_with_replacement_commander(senate_game: Game):
    # Arrange
    game = senate_game
    proconsul, field_consul, war = _setup_replace(game)
    campaign = Campaign.objects.create(
        game=game, commander=proconsul, war=war, recently_deployed=False
    )
    _setup_campaign_forces(game, campaign)
    legions = [Legion.objects.create(game=game, number=i) for i in range(11, 14)]
    fleet = Fleet.objects.create(game=game, number=6)
    create_test_motion(
        game,
        votes_yea=15,
        measure_type=Measure.Type.REPLACE_PROCONSUL,
        parameters={
            "campaign": campaign.id,
            "new_commander": field_consul.id,
            "legion_ids": [l.id for l in legions],
            "fleet_ids": [fleet.id],
        },
    )
    complete_voting(game)

    # Act
    tick(game.id, FakeRandomResolver())

    # Assert
    campaign.refresh_from_db()
    assert campaign.commander_id == field_consul.id
    assert campaign.legions.count() == 13
    assert campaign.fleets.count() == 6
    logs = Log.objects.filter(game=game)
    assert logs.filter(
        text="Fabius departed Rome, relieving Julius in the 1st Punic War and adding 3 legions (XI–XIII) and 1 fleet (VI). Julius returned to Rome."
    ).exists()


@pytest.mark.django_db
@pytest.mark.parametrize(
    "new_legions, new_fleets, forces_text",
    [
        (0, 0, ""),
        (3, 0, " and sending 3 additional legions (I–III)"),
        (1, 2, " and sending 1 additional legion (I) and 2 fleets (I and II)"),
    ],
)
def test_replacement_motion_names_additional_forces(
    proconsul_campaign: Game, new_legions: int, new_fleets: int, forces_text: str
):
    # Arrange
    game = proconsul_campaign
    field_consul = Senator.objects.get(game=game, family_name="Fabius")
    legions = [
        Legion.objects.create(game=game, number=i + 1) for i in range(new_legions)
    ]
    fleets = [Fleet.objects.create(game=game, number=i + 1) for i in range(new_fleets)]

    # Act
    description = ReplaceProconsulMeasure.get_description(
        game.id,
        {
            "campaign": Campaign.objects.get(game=game).id,
            "new_commander": field_consul.id,
            "legion_ids": [l.id for l in legions],
            "fleet_ids": [f.id for f in fleets],
        },
    )

    # Assert
    assert (
        description
        == f"Relieve Julius of command in the 1st Punic War, replacing him with Fabius{forces_text}"
    )


@pytest.mark.django_db
def test_additional_forces_count_toward_replacement_requirements(senate_game: Game):
    # Arrange
    game = senate_game
    proconsul, field_consul, war = _setup_replace(game)
    campaign = Campaign.objects.create(
        game=game, commander=proconsul, war=war, recently_deployed=False
    )
    Legion.objects.create(game=game, number=1, campaign=campaign)
    legions = [Legion.objects.create(game=game, number=i) for i in range(2, 11)]
    fleets = [Fleet.objects.create(game=game, number=i) for i in range(1, 6)]
    parameters = {"campaign": campaign.id, "new_commander": field_consul.id}
    reinforced_parameters = {
        **parameters,
        "legion_ids": [l.id for l in legions],
        "fleet_ids": [f.id for f in fleets],
    }
    projection = GameStateProjection(GameStateSnapshot(game.id))

    # Act
    errors = ReplaceProconsulMeasure.validate(projection, parameters)
    consents = ReplaceProconsulMeasure.get_consent_senator_ids(projection, parameters)
    reinforced_errors = ReplaceProconsulMeasure.validate(
        projection, reinforced_parameters
    )
    reinforced_consents = ReplaceProconsulMeasure.get_consent_senator_ids(
        projection, reinforced_parameters
    )

    # Assert
    assert errors == [insufficient_fleet_support(5)]
    assert consents == [field_consul.id]
    assert reinforced_errors == []
    assert reinforced_consents == []


@pytest.mark.django_db
def test_deployed_forces_cannot_accompany_replacement_commander(senate_game: Game):
    # Arrange
    game = senate_game
    proconsul, field_consul, war = _setup_replace(game)
    campaign = Campaign.objects.create(
        game=game, commander=proconsul, war=war, recently_deployed=False
    )
    _setup_campaign_forces(game, campaign)
    deployed_legion = campaign.legions.first()
    assert deployed_legion is not None

    # Act
    errors = ReplaceProconsulMeasure.validate(
        GameStateProjection(GameStateSnapshot(game.id)),
        {
            "campaign": campaign.id,
            "new_commander": field_consul.id,
            "legion_ids": [deployed_legion.id],
        },
    )

    # Assert
    assert errors == [legion_not_available(deployed_legion.id, "deployment")]
