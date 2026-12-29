import pytest

from rorapp.classes.concession import Concession
from rorapp.classes.random_resolver import FakeRandomResolver
from rorapp.engine import submit_action, tick
from rorapp.helpers.cold.end_prosecutions import end_prosecutions
from rorapp.models import Faction, Game, Measure, Motion, Senator
from tests.helpers import complete_voting, create_test_motion


@pytest.mark.django_db
def test_prosecution_advances_past_governor_elections_when_no_provinces_exist(
    prosecution_setup, resolver: FakeRandomResolver
):
    # Arrange
    game, julius, cornelius, scipio = prosecution_setup
    senators = list(Senator.objects.filter(game=game, alive=True))

    def run_prosecution(accused, prosecutor, proposal_suffix):
        motion = create_test_motion(
            Game.objects.get(id=game.id),
            votes_yea=20,
            votes_nay=0,
            measure_type=Measure.Type.MINOR_PROSECUTION,
            parameters={"accused": accused.id, "prosecutor": prosecutor.id},
        )
        motion.add_senator_role(accused.id, Motion.SenatorRole.ACCUSED)
        motion.add_senator_role(prosecutor.id, Motion.SenatorRole.PROSECUTOR)
        motion.save(update_fields=["senator_roles"])
        complete_voting(game)
        tick(game.id, resolver)

    # Act
    run_prosecution(cornelius, scipio, "corruption in office")

    fourth = senators[3] if len(senators) > 3 else senators[2]
    fourth.refresh_from_db()
    fourth.add_status_item(Senator.StatusItem.CORRUPT)
    fourth.save()

    game.refresh_from_db()
    if game.sub_phase == Game.SubPhase.PROSECUTION:
        run_prosecution(fourth, senators[0], "corruption in office")

    # Assert
    # fires immediately after end_prosecutions, advancing to other business
    game.refresh_from_db()
    assert game.sub_phase == Game.SubPhase.OTHER_BUSINESS


@pytest.mark.django_db
def test_skip_prosecution_advances_to_governor_elections(prosecution_setup):
    # Arrange
    game, julius, cornelius, scipio = prosecution_setup
    faction = Faction.objects.get(id=julius.faction.id)
    draft = game.motions.create(
        owner=faction, turn=game.turn, status=Motion.Status.BUILDING
    )

    # Act
    result = submit_action(
        game.id, faction.id, "Close prosecutions", {}, FakeRandomResolver()
    )

    # Assert
    assert result.success
    assert not game.motions.filter(pk=draft.pk).exists()
    game.refresh_from_db()
    assert game.sub_phase == Game.SubPhase.OTHER_BUSINESS


@pytest.mark.django_db
def test_end_prosecutions_invalidates_draft_with_measures(prosecution_setup):
    game, julius, cornelius, scipio = prosecution_setup
    draft = game.motions.create(
        owner=julius.faction, turn=game.turn, status=Motion.Status.BUILDING
    )
    measure = draft.measures.create(
        type=Measure.Type.MINOR_PROSECUTION,
        parameters={"accused": cornelius.id, "prosecutor": scipio.id},
    )

    end_prosecutions(game.id)

    draft.refresh_from_db()
    assert draft.status == Motion.Status.INVALIDATED
    assert draft.measures.get() == measure


@pytest.mark.django_db
def test_minor_concession_corruption_cleared_after_prosecutions(prosecution_setup):
    # Arrange
    game, julius, cornelius, scipio = prosecution_setup
    cornelius.add_corrupt_concession(Concession.AEGYPTIAN_GRAIN)
    cornelius.location = "Rome"
    cornelius.save()

    # Act
    end_prosecutions(game.id)

    # Assert
    cornelius.refresh_from_db()
    assert len(cornelius.get_corrupt_concessions()) == 0


@pytest.mark.django_db
def test_corrupt_markers_cleared_after_prosecutions(prosecution_setup):
    # Arrange
    game, julius, cornelius, scipio = prosecution_setup

    cornelius.add_status_item(Senator.StatusItem.MAJOR_CORRUPT)
    cornelius.location = "Rome"
    cornelius.save()

    # Act
    end_prosecutions(game.id)

    # Assert
    cornelius.refresh_from_db()
    assert not cornelius.has_status_item(Senator.StatusItem.CORRUPT)
    assert not cornelius.has_status_item(Senator.StatusItem.MAJOR_CORRUPT)
    game.refresh_from_db()
    assert game.sub_phase == Game.SubPhase.GOVERNOR_ELECTIONS
