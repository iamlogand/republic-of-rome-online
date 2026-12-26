import pytest
from rorapp.classes.faction_status_item import FactionStatusItem
from rorapp.classes.random_resolver import FakeRandomResolver
from rorapp.engine import GameEngine
from rorapp.helpers.cold.active_motion import has_active_proposal, get_voting_motion
from rorapp.models import AvailableAction, Faction, Game, Measure, Senator
from tests.helpers import create_test_motion


@pytest.mark.django_db
def test_popular_appeal_adds_yea_votes(prosecution_setup, resolver: FakeRandomResolver):
    # Arrange
    game, julius, cornelius, scipio = prosecution_setup

    cornelius_faction = Faction.objects.get(id=cornelius.faction.id)
    cornelius_faction.add_status_item(FactionStatusItem.CALLED_TO_VOTE)
    cornelius_faction.save()

    cornelius.popularity = 0
    cornelius.add_status_item(Senator.StatusItem.ACCUSED)
    cornelius.save()
    scipio.add_status_item(Senator.StatusItem.PROSECUTOR)
    scipio.save()

    create_test_motion(
        game,
        measure_type=Measure.Type.MINOR_PROSECUTION,
        parameters={"accused": cornelius.id},
    )

    resolver.dice_rolls = [2, 3]

    # Act
    GameEngine.submit_action(game.id, cornelius_faction.id, "Call popular appeal", {}, resolver)

    # Assert
    motion = get_voting_motion(game)
    assert motion is not None
    assert motion.votes_yea == 1


@pytest.mark.django_db
def test_popular_appeal_kills_accused_on_deadly_result(prosecution_setup, resolver: FakeRandomResolver):
    # Arrange
    game, julius, cornelius, scipio = prosecution_setup

    cornelius_faction = Faction.objects.get(id=cornelius.faction.id)
    cornelius_faction.add_status_item(FactionStatusItem.CALLED_TO_VOTE)
    cornelius_faction.save()

    cornelius.popularity = -9
    cornelius.add_status_item(Senator.StatusItem.ACCUSED)
    cornelius.save()
    scipio.add_status_item(Senator.StatusItem.PROSECUTOR)
    scipio.save()

    create_test_motion(
        game,
        measure_type=Measure.Type.MINOR_PROSECUTION,
        parameters={"accused": cornelius.id},
    )

    resolver.dice_rolls = [1, 1]

    # Act
    GameEngine.submit_action(game.id, cornelius_faction.id, "Call popular appeal", {}, resolver)

    # Assert
    cornelius.refresh_from_db()
    is_dead = not cornelius.alive or cornelius.generation > 1
    assert is_dead


@pytest.mark.django_db
def test_popular_appeal_frees_accused_on_high_result(prosecution_setup, resolver: FakeRandomResolver):
    # Arrange
    game, julius, cornelius, scipio = prosecution_setup

    cornelius_faction = Faction.objects.get(id=cornelius.faction.id)
    cornelius_faction.add_status_item(FactionStatusItem.CALLED_TO_VOTE)
    cornelius_faction.save()

    cornelius.popularity = 9
    cornelius.add_status_item(Senator.StatusItem.ACCUSED)
    cornelius.save()
    scipio.add_status_item(Senator.StatusItem.PROSECUTOR)
    scipio.save()

    create_test_motion(
        game,
        measure_type=Measure.Type.MINOR_PROSECUTION,
        parameters={"accused": cornelius.id},
    )

    resolver.dice_rolls = [5, 5]

    # Act
    GameEngine.submit_action(game.id, cornelius_faction.id, "Call popular appeal", {}, resolver)

    # Assert
    cornelius.refresh_from_db()
    assert cornelius.alive
    assert not has_active_proposal(game)


@pytest.mark.django_db
def test_accused_faction_can_vote_after_popular_appeal(prosecution_setup, resolver: FakeRandomResolver):
    # Arrange
    game, julius, cornelius, scipio = prosecution_setup

    cornelius_faction = Faction.objects.get(id=cornelius.faction.id)
    cornelius_faction.add_status_item(FactionStatusItem.CALLED_TO_VOTE)
    cornelius_faction.save()

    cornelius.popularity = 0
    cornelius.add_status_item(Senator.StatusItem.ACCUSED)
    cornelius.save()
    scipio.add_status_item(Senator.StatusItem.PROSECUTOR)
    scipio.save()

    create_test_motion(
        game,
        measure_type=Measure.Type.MINOR_PROSECUTION,
        parameters={"accused": cornelius.id},
    )

    resolver.dice_rolls = [2, 3]

    # Act
    GameEngine.submit_action(game.id, cornelius_faction.id, "Call popular appeal", {}, resolver)

    # Assert
    accused_faction_action_names = [
        a.base_name for a in AvailableAction.objects.filter(game=game, faction=cornelius_faction)
    ]
    assert "Vote yea" in accused_faction_action_names
