import pytest
from rorapp.game_state.game_state_projection import GameStateProjection
from rorapp.game_state.game_state_snapshot import GameStateSnapshot
from rorapp.measures.minor_prosecution import MinorProsecutionMeasure
from rorapp.models import Game, Senator


@pytest.mark.django_db
def test_a_senator_with_a_corrupt_marker_can_be_prosecuted_for_provincial_corruption(
    senate_prosecution_game: Game,
):
    # Arrange
    accused = next(
        s
        for s in Senator.objects.filter(game=senate_prosecution_game, alive=True)
        if s.has_status_item(Senator.StatusItem.CORRUPT)
    )
    projection = GameStateProjection(GameStateSnapshot(senate_prosecution_game.id))

    # Act
    options = MinorProsecutionMeasure.get_options(projection)

    # Assert
    accused_option = next(o for o in options["accused"] if o["id"] == accused.id)
    assert "provincial corruption" in accused_option["reasons"]
