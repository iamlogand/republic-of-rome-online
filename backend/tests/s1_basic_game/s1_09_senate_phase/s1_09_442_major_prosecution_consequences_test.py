import pytest

from rorapp.classes.random_resolver import FakeRandomResolver
from rorapp.engine import tick
from rorapp.models import Measure, Motion, Senator
from tests.helpers import complete_voting, create_test_motion


@pytest.mark.django_db
def test_major_prosecution_guilty_kills_senator(prosecution_setup, resolver: FakeRandomResolver):
    # Arrange
    game, julius, cornelius, scipio = prosecution_setup

    cornelius.add_status_item(Senator.StatusItem.MAJOR_CORRUPT)
    cornelius.save()

    motion = create_test_motion(
        game,
        votes_yea=20,
        votes_nay=5,
        measure_type=Measure.Type.MAJOR_PROSECUTION,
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
    is_dead = not cornelius.alive or cornelius.generation > 1
    assert is_dead
