import pytest

from rorapp.classes.random_resolver import FakeRandomResolver
from rorapp.engine import run_measure_pipeline, tick
from rorapp.game_state.game_state_projection import GameStateProjection
from rorapp.game_state.game_state_snapshot import GameStateSnapshot
from rorapp.measures.meta.measure_validate_reasons import INVALID_CAMPAIGN
from rorapp.measures.reinforce_proconsul import ReinforceProconsulMeasure
from rorapp.models import Campaign, Fleet, Game, Legion, Measure, Motion, Senator
from tests.helpers import complete_voting, create_test_motion


def _setup_pass_reinforce_proposal(game: Game, campaign_id: int, legion_ids: list, fleet_ids: list = []):
    game.refresh_from_db()
    create_test_motion(
        game,
        votes_yea=15,
        measure_type=Measure.Type.REINFORCE_PROCONSUL,
        parameters={
            "campaign": campaign_id,
            "legion_ids": legion_ids,
            "fleet_ids": fleet_ids,
        },
    )
    complete_voting(game)
    tick(game.id, FakeRandomResolver())


def _setup_pass_deploy_proposal(game: Game, commander_id: int, war_id: int, legion_ids: list, fleet_ids: list = []):
    game.refresh_from_db()
    create_test_motion(
        game,
        votes_yea=15,
        measure_type=Measure.Type.DEPLOY_FORCES,
        parameters={
            "commander": commander_id,
            "war": war_id,
            "legion_ids": legion_ids,
            "fleet_ids": fleet_ids,
        },
    )
    complete_voting(game)
    tick(game.id, FakeRandomResolver())


def _setup_pass_replace_proposal(game: Game, campaign_id: int, new_commander_id: int):
    game.refresh_from_db()
    create_test_motion(
        game,
        votes_yea=15,
        measure_type=Measure.Type.REPLACE_PROCONSUL,
        parameters={
            "campaign": campaign_id,
            "new_commander": new_commander_id,
        },
    )
    complete_voting(game)
    tick(game.id, FakeRandomResolver())


@pytest.mark.django_db
def test_forces_added_to_campaign_on_reinforcement(proconsul_campaign: Game):
    # Arrange
    game = proconsul_campaign

    deployed_legions = [Legion.objects.create(game=game, number=i) for i in range(1, 6)]
    reserve_legions = [Legion.objects.create(game=game, number=i) for i in range(6, 11)]

    campaign = Campaign.objects.get(game=game)
    for number in range(1, 6):
        Fleet.objects.create(game=game, number=number, campaign=campaign)
    for legion in deployed_legions:
        legion.campaign = campaign
        legion.save()

    # Act
    _setup_pass_reinforce_proposal(game, campaign.id, [l.id for l in reserve_legions])

    # Assert
    campaign.refresh_from_db()
    for legion in deployed_legions + reserve_legions:
        legion.refresh_from_db()
        assert legion.campaign_id == campaign.id


@pytest.mark.django_db
def test_recently_deployed_campaign_cannot_be_reinforced(proconsul_campaign: Game):
    # Arrange
    game = proconsul_campaign
    reserve_legions = [Legion.objects.create(game=game, number=i) for i in range(6, 11)]

    campaign = Campaign.objects.get(game=game)
    campaign.recently_deployed = True
    campaign.save()

    # Act
    errors = ReinforceProconsulMeasure.validate(
        GameStateProjection(GameStateSnapshot(game.id)),
        {
            "campaign": campaign.id,
            "legion_ids": [l.id for l in reserve_legions],
            "fleet_ids": [],
        },
    )

    # Assert
    assert INVALID_CAMPAIGN in errors
    for legion in reserve_legions:
        legion.refresh_from_db()
        assert legion.campaign_id is None


@pytest.mark.django_db
def test_commander_taking_over_uncommanded_campaign_cannot_be_reinforced_in_same_senate(
    proconsul_campaign: Game,
):
    # Arrange
    game = proconsul_campaign
    former_proconsul = Senator.objects.get(game=game, family_name="Julius")
    former_proconsul.remove_title(Senator.Title.PROCONSUL)
    former_proconsul.location = "Rome"
    former_proconsul.save()
    field_consul = Senator.objects.get(game=game, family_name="Fabius")
    field_consul.add_title(Senator.Title.FIELD_CONSUL)
    field_consul.save()

    campaign = Campaign.objects.get(game=game)
    campaign.commander = None
    campaign.save()
    for number in range(1, 11):
        Legion.objects.create(game=game, number=number, campaign=campaign)
    for number in range(1, 6):
        Fleet.objects.create(game=game, number=number, campaign=campaign)
    legion_11 = Legion.objects.create(game=game, number=11)
    Legion.objects.create(game=game, number=12)
    war = campaign.war

    # Act
    _setup_pass_deploy_proposal(game, field_consul.id, war.id, [legion_11.id])

    # Assert
    campaign.refresh_from_db()
    assert campaign.commander_id == field_consul.id
    assert not game.actions.filter(base_name="Propose reinforcing proconsul").exists()


@pytest.mark.django_db
def test_commander_replacing_proconsul_cannot_be_reinforced_in_same_senate(
    proconsul_campaign: Game,
):
    # Arrange
    game = proconsul_campaign
    field_consul = Senator.objects.get(game=game, family_name="Fabius")
    field_consul.add_title(Senator.Title.FIELD_CONSUL)
    field_consul.save()

    campaign = Campaign.objects.get(game=game)
    for number in range(1, 11):
        Legion.objects.create(game=game, number=number, campaign=campaign)
    for number in range(1, 6):
        Fleet.objects.create(game=game, number=number, campaign=campaign)
    Legion.objects.create(game=game, number=11)

    # Act
    _setup_pass_replace_proposal(game, campaign.id, field_consul.id)

    # Assert
    campaign.refresh_from_db()
    assert campaign.commander_id == field_consul.id
    assert not game.actions.filter(base_name="Propose reinforcing proconsul").exists()


@pytest.mark.django_db
def test_recently_reinforced_campaign_can_be_reinforced_again(proconsul_campaign: Game):
    # Arrange
    game = proconsul_campaign
    first_batch = [Legion.objects.create(game=game, number=i) for i in range(1, 6)]
    second_batch = [Legion.objects.create(game=game, number=i) for i in range(6, 11)]
    third_batch = [Legion.objects.create(game=game, number=i) for i in range(11, 16)]

    campaign = Campaign.objects.get(game=game)
    campaign.recently_reinforced = True
    campaign.save()
    for number in range(1, 6):
        Fleet.objects.create(game=game, number=number, campaign=campaign)
    for legion in first_batch:
        legion.campaign = campaign
        legion.save()

    _setup_pass_reinforce_proposal(game, campaign.id, [l.id for l in second_batch])

    # Act
    _setup_pass_reinforce_proposal(game, campaign.id, [l.id for l in third_batch])

    # Assert
    for legion in first_batch + second_batch + third_batch:
        legion.refresh_from_db()
        assert legion.campaign_id == campaign.id


@pytest.mark.django_db
def test_uncommanded_campaign_cannot_be_reinforced(proconsul_campaign: Game):
    # Arrange
    game = proconsul_campaign
    reserve_legions = [Legion.objects.create(game=game, number=i) for i in range(6, 11)]

    campaign = Campaign.objects.get(game=game)
    campaign.commander = None
    campaign.save()

    # Act
    errors = ReinforceProconsulMeasure.validate(
        GameStateProjection(GameStateSnapshot(game.id)),
        {
            "campaign": campaign.id,
            "legion_ids": [l.id for l in reserve_legions],
            "fleet_ids": [],
        },
    )

    # Assert
    assert INVALID_CAMPAIGN in errors
    for legion in reserve_legions:
        legion.refresh_from_db()
        assert legion.campaign_id is None


@pytest.mark.django_db
def test_fleet_support_can_be_restored_by_successive_reinforcements(
    proconsul_campaign: Game,
):
    # Arrange
    game = proconsul_campaign
    campaign = Campaign.objects.get(game=game)
    Legion.objects.create(game=game, number=1, campaign=campaign)
    fleets = [Fleet.objects.create(game=game, number=i) for i in range(1, 6)]

    # Act
    _setup_pass_reinforce_proposal(game, campaign.id, [], [f.id for f in fleets[:2]])
    _setup_pass_reinforce_proposal(game, campaign.id, [], [f.id for f in fleets[2:]])

    # Assert
    for fleet in fleets:
        fleet.refresh_from_db()
        assert fleet.campaign_id == campaign.id


@pytest.mark.django_db
def test_partly_reinforced_proconsul_is_recalled_when_senate_closes(
    proconsul_campaign: Game, resolver: FakeRandomResolver
):
    # Arrange
    game = proconsul_campaign
    campaign = Campaign.objects.get(game=game)
    proconsul = campaign.commander
    assert proconsul is not None
    Legion.objects.create(game=game, number=1, campaign=campaign)
    fleet = Fleet.objects.create(game=game, number=1)
    _setup_pass_reinforce_proposal(game, campaign.id, [], [fleet.id])
    fleet.refresh_from_db()
    assert fleet.campaign_id == campaign.id
    game.refresh_from_db()
    game.sub_phase = Game.SubPhase.END
    game.save()

    # Act
    tick(game.id, resolver)

    # Assert
    proconsul.refresh_from_db()
    fleet.refresh_from_db()
    assert proconsul.location == "Rome"
    assert fleet.campaign_id is None


@pytest.mark.django_db
def test_proconsul_cannot_refuse_reinforcements_that_leave_him_outmatched(
    proconsul_campaign: Game,
):
    # Arrange
    game = proconsul_campaign
    campaign = Campaign.objects.get(game=game)
    assert campaign.commander is not None
    assert campaign.commander.faction_id is not None
    Legion.objects.create(game=game, number=1, campaign=campaign)
    for number in range(1, 6):
        Fleet.objects.create(game=game, number=number, campaign=campaign)
    legion = Legion.objects.create(game=game, number=2)
    owner = game.factions.exclude(id=campaign.commander.faction_id).first()
    assert owner is not None
    motion = Motion.objects.create(
        game=game, status=Motion.Status.BUILDING, turn=game.turn, owner=owner
    )
    measure = Measure.objects.create(
        motion=motion,
        type=Measure.Type.REINFORCE_PROCONSUL,
        parameters={
            "campaign": campaign.id,
            "legion_ids": [legion.id],
            "fleet_ids": [],
        },
    )

    # Act
    run_measure_pipeline(motion)

    # Assert
    measure.refresh_from_db()
    assert measure.validation_errors == []
    assert GameStateSnapshot(game.id).consent_requirements[measure.id] == ()
