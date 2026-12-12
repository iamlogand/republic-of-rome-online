import pytest
from rorapp.actions.propose_minor_prosecution import ProposeMinorProsecutionAction
from rorapp.classes.random_resolver import FakeRandomResolver
from rorapp.models import Game, Senator


@pytest.mark.django_db
def test_a_senator_with_a_corrupt_marker_can_be_prosecuted_for_provincial_corruption(
    senate_prosecution_game: Game, resolver: FakeRandomResolver
):
    # Arrange
    senators = list(Senator.objects.filter(game=senate_prosecution_game, alive=True))
    censor = next(s for s in senators if s.has_title(Senator.Title.CENSOR))
    accused = next(s for s in senators if s.has_status_item(Senator.StatusItem.CORRUPT))
    prosecutor = next(s for s in senators if s not in (censor, accused))
    assert censor.faction_id is not None
    selection = {
        "Accused": accused.id,
        "Reason": "provincial corruption",
        "Prosecutor": prosecutor.id,
    }

    # Act
    result = ProposeMinorProsecutionAction().execute(
        senate_prosecution_game.id, censor.faction_id, selection, resolver
    )

    # Assert
    assert result.success
    senate_prosecution_game.refresh_from_db()
    assert (
        senate_prosecution_game.current_proposal
        == f"Prosecute {accused.display_name} for provincial corruption"
    )
