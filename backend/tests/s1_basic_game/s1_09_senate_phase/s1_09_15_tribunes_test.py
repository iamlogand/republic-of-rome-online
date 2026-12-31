import pytest
from rorapp.actions.cancel_tribune import CancelTribuneAction
from rorapp.classes.random_resolver import FakeRandomResolver
from rorapp.engine import submit_action
from rorapp.game_state.game_state_snapshot import GameStateSnapshot
from rorapp.models import Faction, Game, Motion

from tests.helpers import create_test_motion


@pytest.mark.django_db
def test_faction_with_played_tribune_and_no_proposal_can_cancel(
    senate_game: Game, resolver: FakeRandomResolver
):
    # Arrange
    game = senate_game
    faction = Faction.objects.filter(game=game).first()
    assert faction is not None
    Motion.objects.create(
        game=game,
        turn=game.turn,
        owner=faction,
        status=Motion.Status.PENDING,
        proposed_via_tribune=True,
    )

    # Act
    result = submit_action(game.id, faction.id, "Cancel Tribune", {}, resolver)

    # Assert
    assert result.success
    assert not Motion.objects.filter(game=game, proposed_via_tribune=True).exists()


@pytest.mark.django_db
def test_faction_cannot_cancel_tribune_when_proposal_is_on_floor(
    senate_game: Game, resolver: FakeRandomResolver
):
    # Arrange
    game = senate_game
    create_test_motion(game)
    faction = Faction.objects.filter(game=game).first()
    assert faction is not None
    Motion.objects.create(
        game=game,
        turn=game.turn,
        owner=faction,
        status=Motion.Status.PENDING,
        proposed_via_tribune=True,
    )

    snapshot = GameStateSnapshot(game.id)

    # Act
    allowed = CancelTribuneAction.is_allowed(snapshot, faction.id)

    # Assert
    assert allowed is None
