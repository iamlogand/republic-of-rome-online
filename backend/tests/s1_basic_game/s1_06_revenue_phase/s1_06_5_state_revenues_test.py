import pytest
from rorapp.models import Game
from rorapp.engine import GameEngine


@pytest.mark.django_db
def test_state_earns_base_revenue(revenue_game: Game):
    # Act
    GameEngine.tick(revenue_game.id)

    # Assert
    revenue_game.refresh_from_db()
    assert revenue_game.state_treasury == 300
