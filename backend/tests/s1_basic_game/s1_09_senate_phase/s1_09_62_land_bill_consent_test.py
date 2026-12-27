import pytest
from rorapp.classes.random_resolver import FakeRandomResolver
from rorapp.engine import submit_action
from rorapp.measures.pass_land_bill import PassLandBillMeasure
from rorapp.models import Faction, Game, Log, Measure, Motion, Senator


def _senators_from_different_factions(game: Game) -> tuple:
    """Return (sponsor, cosponsor) where sponsor is in the PM's faction."""
    pm_faction = next(
        f
        for f in Faction.objects.filter(game=game)
        if any(
            s.has_title(Senator.Title.PRESIDING_MAGISTRATE)
            for s in f.senators.all()
        )
    )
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
    # Create a log entry for prepare_for_voting to append to
    Log.create_object(game.id, "Proposal submitted.")
    measure = motion.measures.first()
    assert measure is not None
    PassLandBillMeasure.prepare_for_voting(
        game, motion, dict(measure.parameters)
    )
    return motion


@pytest.mark.django_db
def test_propose_land_bill_sets_consent_required_on_out_of_faction_cosponsor(
    senate_game: Game,
):
    # Arrange
    sponsor, cosponsor, pm_faction = _senators_from_different_factions(senate_game)

    # Act
    _create_land_bill_motion(senate_game, sponsor, cosponsor, pm_faction)

    # Assert
    sponsor.refresh_from_db()
    cosponsor.refresh_from_db()
    # Sponsor is in the PM faction, so no consent needed
    assert not sponsor.has_status_item(Senator.StatusItem.CONSENT_REQUIRED)
    # Cosponsor is in a different faction, so consent required
    assert cosponsor.has_status_item(Senator.StatusItem.CONSENT_REQUIRED)


@pytest.mark.django_db
def test_propose_land_bill_sets_description(senate_game: Game):
    # Arrange
    sponsor, cosponsor, pm_faction = _senators_from_different_factions(senate_game)

    # Act
    motion = _create_land_bill_motion(senate_game, sponsor, cosponsor, pm_faction)
    measure = motion.measures.first()
    assert measure is not None
    description = PassLandBillMeasure.get_description(
        senate_game.id, dict(measure.parameters)
    )

    # Assert
    assert description.startswith("Pass type II land bill")
    assert sponsor.display_name in description
    assert cosponsor.display_name in description


@pytest.mark.django_db
def test_consent_log_is_recorded(senate_game: Game):
    # Arrange
    sponsor, cosponsor, pm_faction = _senators_from_different_factions(senate_game)

    # Act
    _create_land_bill_motion(senate_game, sponsor, cosponsor, pm_faction)

    # Assert
    assert Log.objects.filter(
        game=senate_game,
        text__contains="must consent to sponsor the land bill",
    ).exists()


@pytest.mark.django_db
def test_both_in_faction_senators_need_no_consent(senate_game: Game):
    # Arrange
    pm_faction = next(
        f
        for f in Faction.objects.filter(game=senate_game)
        if any(
            s.has_title(Senator.Title.PRESIDING_MAGISTRATE)
            for s in f.senators.all()
        )
    )
    same_faction_senators = list(
        Senator.objects.filter(
            game=senate_game, alive=True, faction=pm_faction, location="Rome"
        )[:2]
    )
    assert len(same_faction_senators) >= 2
    sponsor, cosponsor = same_faction_senators[0], same_faction_senators[1]

    # Act
    _create_land_bill_motion(senate_game, sponsor, cosponsor, pm_faction)

    # Assert
    sponsor.refresh_from_db()
    cosponsor.refresh_from_db()
    assert not sponsor.has_status_item(Senator.StatusItem.CONSENT_REQUIRED)
    assert not cosponsor.has_status_item(Senator.StatusItem.CONSENT_REQUIRED)


@pytest.mark.django_db
def test_both_out_of_faction_senators_need_consent(senate_game: Game):
    # Arrange
    pm_faction = next(
        f
        for f in Faction.objects.filter(game=senate_game)
        if any(
            s.has_title(Senator.Title.PRESIDING_MAGISTRATE)
            for s in f.senators.all()
        )
    )
    other_senators = list(
        Senator.objects.filter(game=senate_game, alive=True, location="Rome")
        .exclude(faction=pm_faction)
        .order_by("id")[:2]
    )
    assert len(other_senators) >= 2
    sponsor, cosponsor = other_senators[0], other_senators[1]

    # Act
    _create_land_bill_motion(senate_game, sponsor, cosponsor, pm_faction)

    # Assert
    sponsor.refresh_from_db()
    cosponsor.refresh_from_db()
    assert sponsor.has_status_item(Senator.StatusItem.CONSENT_REQUIRED)
    assert cosponsor.has_status_item(Senator.StatusItem.CONSENT_REQUIRED)


@pytest.mark.django_db
def test_refusing_consent_clears_consent_status(
    senate_game: Game, resolver: FakeRandomResolver
):
    # Arrange — create a VOTING motion with consent required
    sponsor, cosponsor, pm_faction = _senators_from_different_factions(senate_game)
    from tests.helpers import create_test_motion

    create_test_motion(
        senate_game,
        measure_type=Measure.Type.PASS_LAND_BILL,
        parameters={
            "bill_type": "II",
            "sponsor": sponsor.id,
            "cosponsor": cosponsor.id,
        },
        senator_roles={str(cosponsor.id): ["consent_required"]},
    )
    cosponsor.add_status_item(Senator.StatusItem.CONSENT_REQUIRED)
    cosponsor.save()
    assert cosponsor.faction is not None

    # Act
    result = submit_action(
        senate_game.id,
        cosponsor.faction.id,
        "Refuse land bill sponsorship",
        {},
        resolver,
    )

    # Assert
    assert result.success
    cosponsor.refresh_from_db()
    assert not cosponsor.has_status_item(Senator.StatusItem.CONSENT_REQUIRED)
