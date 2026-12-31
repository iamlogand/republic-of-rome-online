import pytest

from rorapp.classes.random_resolver import FakeRandomResolver
from rorapp.engine import submit_action
from rorapp.helpers.cold.active_motion import get_voting_motion, has_active_proposal
from rorapp.models import AvailableAction, Faction, Measure, Motion
from tests.helpers import create_test_motion


@pytest.mark.django_db
def test_popular_appeal_adds_yea_votes(prosecution_setup, resolver: FakeRandomResolver):
    # Arrange
    game, julius, cornelius, scipio = prosecution_setup

    cornelius_faction = Faction.objects.get(id=cornelius.faction.id)

    cornelius.popularity = 0
    cornelius.save()

    motion = create_test_motion(
        game,
        measure_type=Measure.Type.MINOR_PROSECUTION,
        parameters={"accused": cornelius.id},
    )
    motion.call_faction_to_vote(cornelius_faction.id)
    motion.add_senator_role(cornelius.id, Motion.SenatorRole.ACCUSED)
    motion.add_senator_role(scipio.id, Motion.SenatorRole.PROSECUTOR)
    motion.save(update_fields=["faction_voting_states", "senator_roles"])

    resolver.dice_rolls = [2, 3]

    # Act
    submit_action(game.id, cornelius_faction.id, "Call Popular Appeal", {}, resolver)

    # Assert
    voting_motion = get_voting_motion(game)
    assert voting_motion is not None
    assert voting_motion.votes_yea == 1


@pytest.mark.django_db
def test_popular_appeal_kills_accused_on_deadly_result(prosecution_setup, resolver: FakeRandomResolver):
    # Arrange
    game, julius, cornelius, scipio = prosecution_setup

    cornelius_faction = Faction.objects.get(id=cornelius.faction.id)

    cornelius.popularity = -9
    cornelius.save()

    motion = create_test_motion(
        game,
        measure_type=Measure.Type.MINOR_PROSECUTION,
        parameters={"accused": cornelius.id},
    )
    motion.call_faction_to_vote(cornelius_faction.id)
    motion.add_senator_role(cornelius.id, Motion.SenatorRole.ACCUSED)
    motion.add_senator_role(scipio.id, Motion.SenatorRole.PROSECUTOR)
    motion.save(update_fields=["faction_voting_states", "senator_roles"])

    resolver.dice_rolls = [1, 1]

    # Act
    submit_action(game.id, cornelius_faction.id, "Call Popular Appeal", {}, resolver)

    # Assert
    cornelius.refresh_from_db()
    is_dead = not cornelius.alive or cornelius.generation > 1
    assert is_dead


@pytest.mark.django_db
def test_popular_appeal_frees_accused_on_high_result(prosecution_setup, resolver: FakeRandomResolver):
    # Arrange
    game, julius, cornelius, scipio = prosecution_setup

    cornelius_faction = Faction.objects.get(id=cornelius.faction.id)

    cornelius.popularity = 9
    cornelius.save()

    motion = create_test_motion(
        game,
        measure_type=Measure.Type.MINOR_PROSECUTION,
        parameters={"accused": cornelius.id},
    )
    motion.call_faction_to_vote(cornelius_faction.id)
    motion.add_senator_role(cornelius.id, Motion.SenatorRole.ACCUSED)
    motion.add_senator_role(scipio.id, Motion.SenatorRole.PROSECUTOR)
    motion.save(update_fields=["faction_voting_states", "senator_roles"])

    resolver.dice_rolls = [5, 5]

    # Act
    submit_action(game.id, cornelius_faction.id, "Call Popular Appeal", {}, resolver)

    # Assert
    cornelius.refresh_from_db()
    assert cornelius.alive
    assert not has_active_proposal(game)


@pytest.mark.django_db
def test_accused_faction_can_vote_after_popular_appeal(prosecution_setup, resolver: FakeRandomResolver):
    # Arrange
    game, julius, cornelius, scipio = prosecution_setup

    cornelius_faction = Faction.objects.get(id=cornelius.faction.id)

    cornelius.popularity = 0
    cornelius.save()

    motion = create_test_motion(
        game,
        measure_type=Measure.Type.MINOR_PROSECUTION,
        parameters={"accused": cornelius.id},
    )
    motion.call_faction_to_vote(cornelius_faction.id)
    motion.add_senator_role(cornelius.id, Motion.SenatorRole.ACCUSED)
    motion.add_senator_role(scipio.id, Motion.SenatorRole.PROSECUTOR)
    motion.save(update_fields=["faction_voting_states", "senator_roles"])

    resolver.dice_rolls = [2, 3]

    # Act
    submit_action(game.id, cornelius_faction.id, "Call Popular Appeal", {}, resolver)

    # Assert
    accused_faction_action_names = [
        a.base_name for a in AvailableAction.objects.filter(game=game, faction=cornelius_faction)
    ]
    assert "Vote yea" in accused_faction_action_names
