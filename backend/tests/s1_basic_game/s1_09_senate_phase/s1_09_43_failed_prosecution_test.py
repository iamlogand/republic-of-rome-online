import pytest

from rorapp.classes.concession import Concession
from rorapp.classes.random_resolver import FakeRandomResolver
from rorapp.engine import tick
from rorapp.models import Motion
from tests.helpers import complete_voting, create_test_motion


@pytest.mark.django_db
def test_minor_prosecution_not_guilty(prosecution_setup, resolver: FakeRandomResolver):
    # Arrange
    game, julius, cornelius, scipio = prosecution_setup
    original_influence = cornelius.influence

    cornelius.add_corrupt_concession(Concession.AEGYPTIAN_GRAIN)
    cornelius.save()

    motion = create_test_motion(game, votes_yea=5, votes_nay=20)
    motion.add_senator_role(cornelius.id, Motion.SenatorRole.ACCUSED)
    motion.add_senator_role(scipio.id, Motion.SenatorRole.PROSECUTOR)
    motion.save(update_fields=["senator_roles"])

    complete_voting(game)

    # Act
    tick(game.id, resolver)

    # Assert
    cornelius.refresh_from_db()
    assert cornelius.influence == original_influence
