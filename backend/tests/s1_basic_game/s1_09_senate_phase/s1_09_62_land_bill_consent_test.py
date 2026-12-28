import pytest
from rorapp.engine import run_measure_pipeline, submit_motion_for_voting
from rorapp.measures.pass_land_bill import PassLandBillMeasure
from rorapp.models import Faction, Game, Measure, Motion, Senator


def _get_pm_faction(game: Game) -> Faction:
    return next(
        f
        for f in Faction.objects.filter(game=game)
        if any(
            s.has_title(Senator.Title.PRESIDING_MAGISTRATE)
            for s in f.senators.all()
        )
    )


def _senators_from_different_factions(game: Game) -> tuple:
    """Return (sponsor, cosponsor, pm_faction) where sponsor is in the PM's faction
    and cosponsor is in a different faction."""
    pm_faction = _get_pm_faction(game)
    sponsor = Senator.objects.filter(
        game=game, alive=True, faction=pm_faction, location="Rome"
    ).exclude(
        titles__contains=Senator.Title.PRESIDING_MAGISTRATE.value
    ).first()
    if sponsor is None:
        sponsor = Senator.objects.filter(
            game=game, alive=True, faction=pm_faction, location="Rome"
        ).first()
    assert sponsor is not None

    cosponsor = (
        Senator.objects.filter(game=game, alive=True, location="Rome")
        .exclude(faction=pm_faction)
        .first()
    )
    assert cosponsor is not None
    return sponsor, cosponsor, pm_faction


def _create_land_bill_motion(game: Game, sponsor, cosponsor, pm_faction) -> Motion:
    """Create a BUILDING motion with a land bill measure and run the pipeline."""
    motion = Motion.objects.create(
        game=game,
        status=Motion.Status.BUILDING,
        turn=game.turn,
        owner=pm_faction,
    )
    Measure.objects.create(
        motion=motion,
        type=Measure.Type.PASS_LAND_BILL,
        parameters={
            "bill_type": "II",
            "sponsor": sponsor.id,
            "cosponsor": cosponsor.id,
        },
    )
    run_measure_pipeline(motion)
    return motion


@pytest.mark.django_db
def test_out_of_faction_cosponsor_requires_consent(senate_game: Game):
    """When the cosponsor is outside the PM's faction, the measure should
    require consent and point at the cosponsor."""
    sponsor, cosponsor, pm_faction = _senators_from_different_factions(senate_game)

    motion = _create_land_bill_motion(senate_game, sponsor, cosponsor, pm_faction)

    measure = Measure.objects.get(motion=motion)
    assert measure.consent_required is True
    assert measure.consent_senator_id == cosponsor.id


@pytest.mark.django_db
def test_both_in_faction_senators_need_no_consent(senate_game: Game):
    """When both sponsor and cosponsor are in the PM's faction, no consent is needed."""
    pm_faction = _get_pm_faction(senate_game)
    same_faction_senators = list(
        Senator.objects.filter(
            game=senate_game, alive=True, faction=pm_faction, location="Rome"
        )[:2]
    )
    assert len(same_faction_senators) >= 2
    sponsor, cosponsor = same_faction_senators[0], same_faction_senators[1]

    motion = _create_land_bill_motion(senate_game, sponsor, cosponsor, pm_faction)

    measure = Measure.objects.get(motion=motion)
    assert measure.consent_required is False


@pytest.mark.django_db
def test_both_out_of_faction_senators_require_consent(senate_game: Game):
    """When both sponsor and cosponsor are outside the PM's faction, consent is required."""
    pm_faction = _get_pm_faction(senate_game)
    other_senators = list(
        Senator.objects.filter(game=senate_game, alive=True, location="Rome")
        .exclude(faction=pm_faction)
        .order_by("id")[:2]
    )
    assert len(other_senators) >= 2
    sponsor, cosponsor = other_senators[0], other_senators[1]

    motion = _create_land_bill_motion(senate_game, sponsor, cosponsor, pm_faction)

    measure = Measure.objects.get(motion=motion)
    assert measure.consent_required is True


@pytest.mark.django_db
def test_submit_motion_blocked_when_consent_not_granted(senate_game: Game):
    """submit_motion_for_voting rejects a motion whose measure still needs consent."""
    sponsor, cosponsor, pm_faction = _senators_from_different_factions(senate_game)

    motion = _create_land_bill_motion(senate_game, sponsor, cosponsor, pm_faction)
    measure = Measure.objects.get(motion=motion)
    assert measure.consent_required is True
    assert measure.consent_granted is False

    success, error = submit_motion_for_voting(senate_game.id, motion, pm_faction)
    assert success is False
    assert "consent" in error.lower()


@pytest.mark.django_db
def test_consent_requested_resets_on_refusal(senate_game: Game):
    """When consent is refused, consent_requested resets to False so it can be re-requested."""
    from rorapp.classes.random_resolver import FakeRandomResolver
    from rorapp.engine import submit_action

    sponsor, cosponsor, pm_faction = _senators_from_different_factions(senate_game)

    motion = _create_land_bill_motion(senate_game, sponsor, cosponsor, pm_faction)
    measure = Measure.objects.get(motion=motion)
    assert measure.consent_required is True
    assert measure.consent_senator_id == cosponsor.id

    # Simulate that consent has been requested
    measure.consent_requested = True
    measure.save(update_fields=["consent_requested"])

    # Refuse consent as the cosponsor's faction
    assert cosponsor.faction is not None
    resolver = FakeRandomResolver()
    result = submit_action(
        senate_game.id,
        cosponsor.faction.id,
        "Refuse consent",
        {},
        resolver,
    )

    assert result.success
    measure.refresh_from_db()
    assert measure.consent_requested is False
    assert measure.consent_granted is False


@pytest.mark.django_db
def test_describe_land_bill(senate_game: Game):
    """get_description returns a human-readable string with sponsor/cosponsor names."""
    sponsor, cosponsor, pm_faction = _senators_from_different_factions(senate_game)

    motion = _create_land_bill_motion(senate_game, sponsor, cosponsor, pm_faction)
    measure = Measure.objects.get(motion=motion)
    description = PassLandBillMeasure.get_description(
        senate_game.id, dict(measure.parameters)
    )

    assert description.startswith("Pass type II land bill")
    assert sponsor.display_name in description
    assert cosponsor.display_name in description
