import pytest
from rorapp.engine import run_measure_pipeline, submit_motion_for_voting
from rorapp.game_state.game_state_projection import GameStateProjection
from rorapp.game_state.game_state_snapshot import GameStateSnapshot
from rorapp.helpers.cold.provinces import province_static_fields
from rorapp.measures.elect_governor import ElectGovernorMeasure
from rorapp.models import Faction, Game, Measure, Motion, Province, Senator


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


def _create_building_motion(game: Game, province: Province, senator: Senator) -> Motion:
    motion = Motion.objects.create(
        game=game,
        status=Motion.Status.BUILDING,
        turn=game.turn,
        owner=_presiding_faction(game),
    )
    Measure.objects.create(
        motion=motion,
        type=Measure.Type.ELECT_GOVERNOR,
        parameters={"province": province.id, "senator": senator.id},
    )
    return motion


@pytest.mark.django_db
def test_pipeline_sets_consent_required_for_returned_governor(
    returned_governor: Senator,
):
    """When a returned governor is nominated and other candidates exist,
    the pipeline marks consent_required=True and sets the consent_senator."""
    game = returned_governor.game
    province = _province(game)
    motion = _create_building_motion(game, province, returned_governor)

    run_measure_pipeline(motion)

    measure = Measure.objects.get(motion=motion)
    assert measure.consent_required is True
    assert measure.consent_senator_id == returned_governor.id
    assert measure.consent_granted is False


@pytest.mark.django_db
def test_pipeline_no_consent_when_all_candidates_are_returned(
    returned_governor: Senator,
):
    """When every eligible candidate is a returned governor, consent is not
    required because there is no alternative (1.09.51 sole-candidate rule)."""
    game = returned_governor.game
    province = _province(game)

    # Mark every non-presiding senator as a returned governor
    for senator in Senator.objects.filter(game=game, alive=True):
        if not senator.has_title(Senator.Title.PRESIDING_MAGISTRATE):
            senator.add_status_item(Senator.StatusItem.RETURNED_GOVERNOR)
            senator.save()

    motion = _create_building_motion(game, province, returned_governor)

    run_measure_pipeline(motion)

    measure = Measure.objects.get(motion=motion)
    assert measure.consent_required is False
    assert measure.consent_senator_id is None


@pytest.mark.django_db
def test_pipeline_no_consent_for_non_returned_senator(
    returned_governor: Senator,
):
    """A senator who is NOT a returned governor never requires consent."""
    game = returned_governor.game
    province = _province(game)

    # Pick a senator who is not the returned governor and not presiding
    non_returned = Senator.objects.filter(game=game, alive=True).exclude(
        id=returned_governor.id,
    ).exclude(
        titles__contains=Senator.Title.PRESIDING_MAGISTRATE.value,
    ).first()
    assert non_returned is not None

    motion = _create_building_motion(game, province, non_returned)

    run_measure_pipeline(motion)

    measure = Measure.objects.get(motion=motion)
    assert measure.consent_required is False
    assert measure.consent_senator_id is None


@pytest.mark.django_db
def test_submit_rejects_motion_with_pending_consent(
    returned_governor: Senator,
):
    """submit_motion_for_voting rejects a motion when consent is required
    but has not been granted."""
    game = returned_governor.game
    province = _province(game)
    motion = _create_building_motion(game, province, returned_governor)

    run_measure_pipeline(motion)

    measure = Measure.objects.get(motion=motion)
    assert measure.consent_required is True
    assert measure.consent_granted is False

    faction = _presiding_faction(game)
    success, error = submit_motion_for_voting(game.id, motion, faction)
    assert success is False
    assert "consent" in error.lower()


@pytest.mark.django_db
def test_submit_accepts_motion_after_consent_granted(
    returned_governor: Senator,
):
    """Once consent is granted on the measure, submit_motion_for_voting
    allows the motion to proceed."""
    game = returned_governor.game
    province = _province(game)
    motion = _create_building_motion(game, province, returned_governor)

    run_measure_pipeline(motion)

    measure = Measure.objects.get(motion=motion)
    assert measure.consent_required is True

    # Simulate granting consent
    measure.consent_granted = True
    measure.consent_requested = True
    measure.consented_senator_ids = [returned_governor.id]
    measure.save()

    faction = _presiding_faction(game)
    success, error = submit_motion_for_voting(game.id, motion, faction)
    assert success is True
    assert error == ""


@pytest.mark.django_db
def test_pipeline_clears_consent_when_errors_present(
    returned_governor: Senator,
):
    """If the measure has validation errors, consent fields are cleared."""
    game = returned_governor.game
    province = _province(game)
    motion = Motion.objects.create(
        game=game,
        status=Motion.Status.BUILDING,
        turn=game.turn,
        owner=_presiding_faction(game),
    )
    # Create a measure with an invalid province (None) so validation fails
    Measure.objects.create(
        motion=motion,
        type=Measure.Type.ELECT_GOVERNOR,
        parameters={"province": None, "senator": returned_governor.id},
    )

    run_measure_pipeline(motion)

    measure = Measure.objects.get(motion=motion)
    assert measure.consent_required is False
    assert measure.consent_senator_id is None
    assert measure.consent_granted is False
    assert len(measure.validation_errors) > 0


@pytest.mark.django_db
def test_unaligned_returned_governor_not_offered(
    returned_governor: Senator,
):
    """An unaligned returned governor cannot consent, so they should not
    appear as available in get_options."""
    game = returned_governor.game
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

    options = ElectGovernorMeasure.get_options(projection)
    available_ids = {
        o["id"] for o in options.get("senator", []) if o.get("available", True)
    }

    assert unaligned.id not in available_ids
    assert returned_governor.id in available_ids
