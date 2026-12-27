import pytest
from rorapp.engine import submit_motion_for_voting
from rorapp.models import Campaign, EnemyLeader, Faction, Fleet, Game, Legion, Log, Measure, Motion, Senator, War


def _build_deploy_motion(
    game: Game,
    commander: Senator,
    war: War,
    legion_ids: list,
    fleet_ids: list,
) -> tuple[Motion, Faction]:
    faction = commander.faction
    assert faction is not None
    motion = Motion.objects.create(
        game=game,
        status=Motion.Status.BUILDING,
        turn=game.turn,
        owner=faction,
    )
    Measure.objects.create(
        motion=motion,
        type=Measure.Type.DEPLOY_FORCES,
        parameters={
            "commander": commander.id,
            "war": war.id,
            "legion_ids": legion_ids,
            "fleet_ids": fleet_ids,
        },
    )
    return motion, faction


def _build_recall_motion(
    game: Game,
    campaign: Campaign,
    legion_ids: list,
    fleet_ids: list,
) -> tuple[Motion, Faction]:
    commander = campaign.commander
    assert commander is not None
    faction = commander.faction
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
            "legion_ids": legion_ids,
            "fleet_ids": fleet_ids,
        },
    )
    return motion, faction


@pytest.mark.django_db
def test_individual_war_leader_strength_counts_toward_minimum_force(
    senate_game: Game,
):
    # Arrange
    game = senate_game
    field_consul = Senator.objects.get(game=game, family_name="Julius")
    field_consul.add_title(Senator.Title.FIELD_CONSUL)
    field_consul.save()
    legions = [Legion.objects.create(game=game, number=i) for i in range(1, 4)]
    fleets = [Fleet.objects.create(game=game, number=i) for i in range(1, 3)]
    war = War.objects.create(
        game=game,
        name="Syrian War",
        index=0,
        land_strength=6,
        fleet_support=2,
        naval_strength=0,
        spoils=45,
        location="Asia Minor",
        status=War.Status.ACTIVE,
    )
    EnemyLeader.objects.create(
        game=game,
        name="Antiochus III",
        war_name="Syrian War",
        strength=5,
        disaster_number=14,
        standoff_number=17,
        active=True,
    )
    motion, faction = _build_deploy_motion(
        game, field_consul, war,
        [l.id for l in legions], [f.id for f in fleets],
    )

    # Act
    submit_motion_for_voting(game.id, motion, faction)

    # Assert
    field_consul.refresh_from_db()
    assert field_consul.has_status_item(Senator.StatusItem.CONSENT_REQUIRED)


@pytest.mark.django_db
def test_recall_below_minimum_sets_consent_required(
    proconsul_campaign: Game,
):
    # Arrange
    game = proconsul_campaign
    war = War.objects.get(game=game, name="1st Punic War")
    war.fleet_support = 0
    war.save()
    campaign = Campaign.objects.get(game=game)
    legions = [
        Legion.objects.create(game=game, number=i, campaign=campaign)
        for i in range(1, 6)
    ]
    proconsul = Senator.objects.get(game=game, family_name="Julius")
    motion, faction = _build_recall_motion(
        game, campaign,
        [legions[0].id, legions[1].id], [],
    )

    # Act
    submit_motion_for_voting(game.id, motion, faction)

    # Assert
    proconsul.refresh_from_db()
    assert proconsul.has_status_item(Senator.StatusItem.CONSENT_REQUIRED)


@pytest.mark.django_db
def test_prepare_for_voting_sets_consent_on_risky_deployment(
    senate_game: Game,
):
    # Arrange
    game = senate_game
    field_consul = Senator.objects.get(game=game, family_name="Julius")
    field_consul.add_title(Senator.Title.FIELD_CONSUL)
    field_consul.save()
    legion = Legion.objects.create(game=game, number=1)
    fleet = Fleet.objects.create(game=game, number=1)
    war = War.objects.create(
        game=game,
        name="Syrian War",
        index=0,
        land_strength=6,
        fleet_support=0,
        naval_strength=0,
        spoils=45,
        location="Asia Minor",
        status=War.Status.ACTIVE,
    )
    EnemyLeader.objects.create(
        game=game,
        name="Antiochus III",
        war_name="Syrian War",
        strength=5,
        disaster_number=14,
        standoff_number=17,
        active=True,
    )
    motion, faction = _build_deploy_motion(
        game, field_consul, war, [legion.id], [],
    )

    # Act
    submit_motion_for_voting(game.id, motion, faction)

    # Assert
    field_consul.refresh_from_db()
    assert field_consul.has_status_item(Senator.StatusItem.CONSENT_REQUIRED)
    assert Log.objects.filter(
        game=game,
        text__contains="must consent to the risky command",
    ).exists()


@pytest.mark.django_db
def test_adequate_force_does_not_require_consent(senate_game: Game):
    # Arrange
    game = senate_game
    field_consul = Senator.objects.get(game=game, family_name="Julius")
    field_consul.add_title(Senator.Title.FIELD_CONSUL)
    field_consul.save()
    legions = [Legion.objects.create(game=game, number=i) for i in range(1, 11)]
    fleets = [Fleet.objects.create(game=game, number=i) for i in range(1, 6)]
    war = War.objects.create(
        game=game,
        name="Syrian War",
        index=0,
        land_strength=6,
        fleet_support=2,
        naval_strength=0,
        spoils=45,
        location="Asia Minor",
        status=War.Status.ACTIVE,
    )
    motion, faction = _build_deploy_motion(
        game, field_consul, war,
        [l.id for l in legions], [f.id for f in fleets],
    )

    # Act
    submit_motion_for_voting(game.id, motion, faction)

    # Assert
    field_consul.refresh_from_db()
    assert not field_consul.has_status_item(Senator.StatusItem.CONSENT_REQUIRED)


@pytest.mark.django_db
def test_adequate_force_prepare_for_voting_does_not_set_consent(
    senate_game: Game,
):
    # Arrange
    game = senate_game
    field_consul = Senator.objects.get(game=game, family_name="Julius")
    field_consul.add_title(Senator.Title.FIELD_CONSUL)
    field_consul.save()
    legions = [Legion.objects.create(game=game, number=i) for i in range(1, 11)]
    fleets = [Fleet.objects.create(game=game, number=i) for i in range(1, 6)]
    war = War.objects.create(
        game=game,
        name="Syrian War",
        index=0,
        land_strength=6,
        fleet_support=2,
        naval_strength=0,
        spoils=45,
        location="Asia Minor",
        status=War.Status.ACTIVE,
    )
    motion, faction = _build_deploy_motion(
        game, field_consul, war,
        [l.id for l in legions], [f.id for f in fleets],
    )

    # Act
    submit_motion_for_voting(game.id, motion, faction)

    # Assert
    field_consul.refresh_from_db()
    assert not field_consul.has_status_item(Senator.StatusItem.CONSENT_REQUIRED)
