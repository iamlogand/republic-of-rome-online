import pytest

from rorapp.classes.random_resolver import FakeRandomResolver
from rorapp.engine import tick
from rorapp.game_state.game_state_projection import GameStateProjection
from rorapp.game_state.game_state_snapshot import GameStateSnapshot
from rorapp.measures.meta.measure_validate_reasons import INVALID_CAMPAIGN
from rorapp.measures.reinforce_proconsul import ReinforceProconsulMeasure
from rorapp.models import Campaign, Fleet, Game, Legion, Measure, Senator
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
    assert not game.actions.filter(base_name="Propose reinforcing Proconsul").exists()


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
    assert not game.actions.filter(base_name="Propose reinforcing Proconsul").exists()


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
