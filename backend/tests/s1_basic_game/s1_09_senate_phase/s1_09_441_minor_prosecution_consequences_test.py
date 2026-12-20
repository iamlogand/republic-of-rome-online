import pytest
from rorapp.classes.faction_status_item import FactionStatusItem
from rorapp.classes.random_resolver import FakeRandomResolver
from rorapp.effects.meta.effect_executor import execute_effects_and_manage_actions
from rorapp.models import Faction, Game, Measure, Senator
from tests.helpers import create_test_motion


def _setup_all_factions_done(game: Game):
    for f in Faction.objects.filter(game=game):
        f.remove_status_item(FactionStatusItem.CALLED_TO_VOTE)
        f.add_status_item(FactionStatusItem.DONE)
        f.save()


@pytest.mark.django_db
def test_minor_prosecution_guilty(prosecution_setup, resolver: FakeRandomResolver):
    # Arrange
    game, julius, cornelius, scipio = prosecution_setup
    prosecutor_influence_before = scipio.influence

    create_test_motion(
        game,
        votes_yea=20,
        votes_nay=5,
        measure_type=Measure.Type.MINOR_PROSECUTION,
        parameters={"accused": cornelius.id, "prosecutor": scipio.id},
    )

    cornelius.add_status_item(Senator.StatusItem.ACCUSED)
    cornelius.save()
    scipio.add_status_item(Senator.StatusItem.PROSECUTOR)
    scipio.save()
    _setup_all_factions_done(game)

    # Act
    execute_effects_and_manage_actions(game.id, resolver)

    # Assert
    cornelius.refresh_from_db()
    scipio.refresh_from_db()
    assert cornelius.influence == 2
    assert not cornelius.has_title(Senator.Title.PRIOR_CONSUL)
    assert len(cornelius.concessions) == 0
    assert scipio.has_title(Senator.Title.PRIOR_CONSUL)
    assert scipio.influence == prosecutor_influence_before + 3


@pytest.mark.django_db
def test_named_in_proposal_cleared_after_prosecution(prosecution_setup, resolver: FakeRandomResolver):
    # Arrange
    game, julius, cornelius, scipio = prosecution_setup

    create_test_motion(
        game,
        votes_yea=20,
        votes_nay=5,
        measure_type=Measure.Type.MINOR_PROSECUTION,
        parameters={"accused": cornelius.id, "prosecutor": scipio.id},
    )

    cornelius.add_status_item(Senator.StatusItem.ACCUSED)
    cornelius.add_status_item(Senator.StatusItem.NAMED_IN_PROPOSAL)
    cornelius.save()
    scipio.add_status_item(Senator.StatusItem.PROSECUTOR)
    scipio.add_status_item(Senator.StatusItem.NAMED_IN_PROPOSAL)
    scipio.save()
    _setup_all_factions_done(game)

    # Act
    execute_effects_and_manage_actions(game.id, resolver)

    # Assert
    cornelius.refresh_from_db()
    scipio.refresh_from_db()
    assert not cornelius.has_status_item(Senator.StatusItem.NAMED_IN_PROPOSAL)
    assert not scipio.has_status_item(Senator.StatusItem.NAMED_IN_PROPOSAL)
