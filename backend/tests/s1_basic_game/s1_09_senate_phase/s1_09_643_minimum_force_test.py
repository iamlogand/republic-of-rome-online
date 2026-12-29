import pytest
from rorapp.game_state.game_state_snapshot import GameStateSnapshot
from rorapp.engine import run_measure_pipeline, submit_motion_for_voting
from rorapp.models import Campaign, EnemyLeader, Faction, Fleet, Game, Legion, Measure, Motion, Senator, War


def _build_deploy_motion(
    game: Game,
    commander: Senator,
    war: War,
    legion_ids: list,
    fleet_ids: list,
    owner: Faction | None = None,
) -> tuple[Motion, Faction]:
    assert commander.faction_id is not None
    faction = owner or game.factions.exclude(id=commander.faction_id).first()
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
    run_measure_pipeline(motion)
    return motion, faction


def _build_recall_motion(
    game: Game,
    campaign: Campaign,
    legion_ids: list,
    fleet_ids: list,
) -> tuple[Motion, Faction]:
    commander = campaign.commander
    assert commander is not None
    assert commander.faction_id is not None
    faction = game.factions.exclude(id=commander.faction_id).first()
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
    run_measure_pipeline(motion)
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

    # Act
    motion, faction = _build_deploy_motion(
        game, field_consul, war,
        [l.id for l in legions], [f.id for f in fleets],
    )

    # Assert - consent required is set on the measure during pipeline
    measure = Measure.objects.get(motion=motion)
    assert GameStateSnapshot(motion.game_id).consent_requirements[measure.id] == (field_consul.id,)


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

    # Act
    motion, faction = _build_recall_motion(
        game, campaign,
        [legions[0].id, legions[1].id], [],
    )

    # Assert - consent required is set on the measure during pipeline
    measure = Measure.objects.get(motion=motion)
    assert GameStateSnapshot(motion.game_id).consent_requirements[measure.id] == (proconsul.id,)


@pytest.mark.django_db
def test_same_faction_risky_deployment_can_be_submitted_without_consent(
    senate_game: Game,
):
    # Arrange
    game = senate_game
    field_consul = Senator.objects.get(game=game, family_name="Julius")
    field_consul.add_title(Senator.Title.FIELD_CONSUL)
    field_consul.save()
    legion = Legion.objects.create(game=game, number=1)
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

    # Act
    faction = field_consul.faction
    assert faction is not None
    motion, _ = _build_deploy_motion(
        game, field_consul, war, [legion.id], [], owner=faction,
    )

    measure = Measure.objects.get(motion=motion)
    assert not GameStateSnapshot(motion.game_id).consent_requirements[measure.id]
    success, error = submit_motion_for_voting(game.id, motion, faction)
    assert success, error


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

    # Act
    motion, faction = _build_deploy_motion(
        game, field_consul, war,
        [l.id for l in legions], [f.id for f in fleets],
    )

    # Assert
    measure = Measure.objects.get(motion=motion)
    assert not GameStateSnapshot(motion.game_id).consent_requirements[measure.id]


@pytest.mark.django_db
def test_submission_blocked_without_consent(senate_game: Game):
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
    EnemyLeader.objects.create(
        game=game,
        name="Antiochus III",
        war_name="Syrian War",
        strength=10,
        disaster_number=14,
        standoff_number=17,
        active=True,
    )
    motion, faction = _build_deploy_motion(
        game, field_consul, war,
        [l.id for l in legions], [f.id for f in fleets],
    )

    # Verify consent is required
    measure = Measure.objects.get(motion=motion)
    assert GameStateSnapshot(motion.game_id).consent_requirements[measure.id]

    # Act - try to submit without consent
    success, error = submit_motion_for_voting(game.id, motion, faction)

    # Assert - submission should be blocked
    assert not success
    assert "consent" in error.lower()


@pytest.mark.django_db
def test_second_recall_uses_projected_force_strength(proconsul_campaign, django_assert_num_queries):
    game = proconsul_campaign
    campaign = Campaign.objects.get(game=game)
    campaign.war.fleet_support = 0
    campaign.war.save()
    commander = campaign.commander
    assert commander is not None
    owner = game.factions.exclude(id=commander.faction_id).first()
    motion = Motion.objects.create(game=game, turn=game.turn, owner=owner, status=Motion.Status.BUILDING)
    legions = [
        Legion.objects.create(game=game, number=i, campaign=campaign)
        for i in range(1, 13)
    ]
    # Either recall alone is safe. Together they leave only two legions.
    for position in range(2):
        Measure.objects.create(
            motion=motion,
            position=position,
            type=Measure.Type.RECALL_FORCES,
            parameters={
                "campaign": campaign.id,
                "legion_ids": [l.id for l in legions[position * 5:position * 5 + 5]],
                "fleet_ids": [],
                "recall_commander": False,
            },
        )
    run_measure_pipeline(motion)
    first, second = motion.measures.order_by("position")
    assert not first.validation_errors and not second.validation_errors
    snapshot = GameStateSnapshot(game.id)
    with django_assert_num_queries(0):
        assert snapshot.outstanding_consents(first) == []
        assert snapshot.outstanding_consents(second) == [commander.id]
