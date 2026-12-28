import pytest

from rorapp.classes.random_resolver import FakeRandomResolver
from rorapp.engine import tick
from rorapp.models import Measure, Motion, Senator
from tests.helpers import complete_voting, create_test_motion


@pytest.mark.django_db
def test_minor_prosecution_guilty(prosecution_setup, resolver: FakeRandomResolver):
    # Arrange
    game, julius, cornelius, scipio = prosecution_setup
    prosecutor_influence_before = scipio.influence

    motion = create_test_motion(
        game,
        votes_yea=20,
        votes_nay=5,
        measure_type=Measure.Type.MINOR_PROSECUTION,
        parameters={"accused": cornelius.id, "prosecutor": scipio.id},
    )
    motion.add_senator_role(cornelius.id, Motion.SenatorRole.ACCUSED)
    motion.add_senator_role(scipio.id, Motion.SenatorRole.PROSECUTOR)
    motion.save(update_fields=["senator_roles"])

    complete_voting(game)

    # Act
    tick(game.id, resolver)

    # Assert
    cornelius.refresh_from_db()
    scipio.refresh_from_db()
    assert cornelius.influence == 2
    assert not cornelius.has_title(Senator.Title.PRIOR_CONSUL)
    assert len(cornelius.concessions) == 0
    assert scipio.has_title(Senator.Title.PRIOR_CONSUL)
    assert scipio.influence == prosecutor_influence_before + 3


@pytest.mark.django_db
def test_resolved_prosecution_retains_named_senators(
    prosecution_setup, resolver: FakeRandomResolver
):
    # Arrange
    game, julius, cornelius, scipio = prosecution_setup

    motion = create_test_motion(
        game,
        votes_yea=20,
        votes_nay=5,
        measure_type=Measure.Type.MINOR_PROSECUTION,
        parameters={"accused": cornelius.id, "prosecutor": scipio.id},
    )
    motion.add_senator_role(cornelius.id, Motion.SenatorRole.ACCUSED)
    motion.add_senator_role(cornelius.id, Motion.SenatorRole.NAMED_IN_PROPOSAL)
    motion.add_senator_role(scipio.id, Motion.SenatorRole.PROSECUTOR)
    motion.add_senator_role(scipio.id, Motion.SenatorRole.NAMED_IN_PROPOSAL)
    motion.save(update_fields=["senator_roles"])

    complete_voting(game)

    # Act
    tick(game.id, resolver)

    # Assert
    motion.refresh_from_db()
    assert motion.status != Motion.Status.VOTING
    assert motion.has_senator_role(cornelius.id, Motion.SenatorRole.NAMED_IN_PROPOSAL)
    assert motion.has_senator_role(scipio.id, Motion.SenatorRole.NAMED_IN_PROPOSAL)
