import pytest
from rorapp.classes.faction_status_item import FactionStatusItem
from rorapp.classes.random_resolver import FakeRandomResolver
from rorapp.engine import submit_action, tick
from rorapp.game_state.game_state_projection import GameStateProjection
from rorapp.game_state.game_state_snapshot import GameStateSnapshot
from rorapp.helpers.cold.provinces import province_static_fields
from rorapp.measures.elect_governor import ElectGovernorMeasure
from rorapp.models import Faction, Game, Log, Measure, Motion, Province, Senator
from tests.helpers import create_test_motion


@pytest.fixture
def returned_governor(basic_game: Game) -> Senator:
    game = basic_game
    game.phase = Game.Phase.SENATE
    game.sub_phase = Game.SubPhase.GOVERNOR_ELECTIONS
    game.save()
    senators = list(Senator.objects.filter(game=game, alive=True).order_by("id"))
    presiding = senators[0]
    presiding.add_title(Senator.Title.ROME_CONSUL)
    presiding.add_title(Senator.Title.HRAO)
    presiding.add_title(Senator.Title.PRESIDING_MAGISTRATE)
    presiding.save()
    Province.objects.create(
        game=game,
        name="Sicilia",
        developed=False,
        **province_static_fields("Sicilia"),
    )
    returned = senators[-1]
    returned.add_status_item(Senator.StatusItem.RETURNED_GOVERNOR)
    returned.save()
    return returned


def _province(game: Game) -> Province:
    return Province.objects.get(game=game, name="Sicilia")


def _presiding_faction(game: Game) -> Faction:
    senator = Senator.objects.get(
        game=game, titles__contains=Senator.Title.PRESIDING_MAGISTRATE.value
    )
    assert senator.faction is not None
    return senator.faction


@pytest.mark.django_db
def test_nominating_a_returned_governor_asks_his_faction_to_consent(
    returned_governor: Senator, resolver: FakeRandomResolver
):
    # Arrange
    game = returned_governor.game
    province = _province(game)
    tick(game.id)

    # Act
    motion = Motion.objects.create(
        game=game,
        status=Motion.Status.BUILDING,
        turn=game.turn,
        owner=_presiding_faction(game),
    )
    Measure.objects.create(
        motion=motion,
        type=Measure.Type.ELECT_GOVERNOR,
        parameters={"province": province.id, "senator": returned_governor.id},
    )
    # Create a log entry for prepare_for_voting to append to
    Log.create_object(game.id, "Proposal submitted.")
    measure = motion.measures.first()
    assert measure is not None
    ElectGovernorMeasure.prepare_for_voting(game, motion, dict(measure.parameters))

    # Assert
    returned_governor.refresh_from_db()
    assert returned_governor.has_status_item(Senator.StatusItem.CONSENT_REQUIRED)
    assert Log.objects.filter(
        game=game,
        text__contains="must consent to govern again this turn",
    ).exists()


@pytest.mark.django_db
def test_accepting_consent_allows_the_vote_to_proceed(
    returned_governor: Senator, resolver: FakeRandomResolver
):
    # Arrange
    game = returned_governor.game
    province = _province(game)
    tick(game.id)

    # Create and pass a motion for the returned governor
    create_test_motion(
        game,
        votes_yea=15,
        measure_type=Measure.Type.ELECT_GOVERNOR,
        parameters={"province": province.id, "senator": returned_governor.id},
    )
    for faction in game.factions.all():
        faction.add_status_item(FactionStatusItem.DONE)
        faction.save()

    # Act
    tick(game.id, resolver)

    # Assert
    province.refresh_from_db()
    returned_governor.refresh_from_db()
    assert province.governor_id == returned_governor.id
    assert returned_governor.location == "Sicilia"
    assert not returned_governor.has_status_item(Senator.StatusItem.RETURNED_GOVERNOR)


@pytest.mark.django_db
def test_refusing_consent_withdraws_the_motion(
    returned_governor: Senator, resolver: FakeRandomResolver
):
    # Arrange
    game = returned_governor.game
    province = _province(game)
    tick(game.id)

    # Create a voting motion with consent required
    create_test_motion(
        game,
        measure_type=Measure.Type.ELECT_GOVERNOR,
        parameters={"province": province.id, "senator": returned_governor.id},
        senator_roles={str(returned_governor.id): ["consent_required"]},
    )
    returned_governor.add_status_item(Senator.StatusItem.CONSENT_REQUIRED)
    returned_governor.save()
    assert returned_governor.faction is not None

    # Act
    result = submit_action(
        game.id, returned_governor.faction.id, "Refuse governorship", {}, resolver
    )

    # Assert
    assert result.success
    returned_governor.refresh_from_db()
    assert not returned_governor.has_status_item(Senator.StatusItem.CONSENT_REQUIRED)


@pytest.mark.django_db
def test_no_consent_needed_when_every_candidate_has_returned(
    returned_governor: Senator,
):
    # Arrange
    game = returned_governor.game
    province = _province(game)
    for senator in Senator.objects.filter(game=game, alive=True):
        if not senator.has_title(Senator.Title.PRESIDING_MAGISTRATE):
            senator.add_status_item(Senator.StatusItem.RETURNED_GOVERNOR)
            senator.save()

    # Act
    motion = Motion.objects.create(
        game=game,
        status=Motion.Status.BUILDING,
        turn=game.turn,
        owner=_presiding_faction(game),
    )
    Measure.objects.create(
        motion=motion,
        type=Measure.Type.ELECT_GOVERNOR,
        parameters={"province": province.id, "senator": returned_governor.id},
    )
    measure = motion.measures.first()
    assert measure is not None
    ElectGovernorMeasure.prepare_for_voting(game, motion, dict(measure.parameters))

    # Assert
    returned_governor.refresh_from_db()
    assert not returned_governor.has_status_item(Senator.StatusItem.CONSENT_REQUIRED)


@pytest.mark.django_db
def test_an_unaligned_returned_governor_is_not_offered(
    returned_governor: Senator,
):
    # Arrange
    game = returned_governor.game
    tick(game.id)
    unaligned = Senator.objects.create(
        family_name="Testonius",
        game=game,
        code="TST",
        military=1,
        oratory=2,
        loyalty=3,
        influence=4,
    )
    unaligned.add_status_item(Senator.StatusItem.RETURNED_GOVERNOR)
    unaligned.save()
    projection = GameStateProjection(GameStateSnapshot(game.id))

    # Act
    options = ElectGovernorMeasure.get_options(projection)
    available_ids = {o["id"] for o in options.get("senator", []) if o.get("available", True)}

    # Assert
    assert unaligned.id not in available_ids
    assert returned_governor.id in available_ids


@pytest.mark.django_db
def test_a_governorship_is_not_a_risky_command(
    returned_governor: Senator, resolver: FakeRandomResolver
):
    # Arrange
    game = returned_governor.game
    province = _province(game)
    tick(game.id)

    # Create a voting motion with consent required for governorship
    create_test_motion(
        game,
        measure_type=Measure.Type.ELECT_GOVERNOR,
        parameters={"province": province.id, "senator": returned_governor.id},
        senator_roles={str(returned_governor.id): ["consent_required"]},
    )
    returned_governor.add_status_item(Senator.StatusItem.CONSENT_REQUIRED)
    returned_governor.save()

    # Assert
    # The risky command accept action should NOT be available
    from rorapp.actions.accept_risky_command import AcceptRiskyCommandAction

    faction = returned_governor.faction
    assert faction is not None
    allowed = AcceptRiskyCommandAction.is_allowed(
        GameStateSnapshot(game.id), faction.id
    )
    assert allowed is None
