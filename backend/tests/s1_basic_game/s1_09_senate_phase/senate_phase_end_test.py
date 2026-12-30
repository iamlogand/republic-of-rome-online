import pytest

from rorapp.effects.senate_phase_end import SenatePhaseEndEffect
from rorapp.game_state.game_state_snapshot import GameStateSnapshot
from rorapp.models import Game, Measure, Motion
from tests.helpers import create_test_motion


@pytest.mark.django_db
@pytest.mark.parametrize("measure_type", [None, Measure.Type.RAISE_FORCES])
def test_senate_end_keeps_only_drafts_with_measures(senate_game, resolver, measure_type):
    game = senate_game
    draft = create_test_motion(
        game, status=Motion.Status.BUILDING, measure_type=measure_type
    )
    game.sub_phase = Game.SubPhase.END
    game.save()

    SenatePhaseEndEffect.execute(game.id, GameStateSnapshot(game.id), resolver)

    if measure_type is None:
        assert not game.motions.filter(pk=draft.pk).exists()
    else:
        draft.refresh_from_db()
        assert draft.status == Motion.Status.INVALIDATED
        assert draft.measures.get().type == measure_type
