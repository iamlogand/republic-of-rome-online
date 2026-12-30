from typing import Any, Dict, List

import pytest

from rorapp.classes.random_resolver import FakeRandomResolver
from rorapp.engine import tick
from rorapp.helpers.cold.active_motion import (
    get_defeated_measures,
    get_disbanded_numbers,
)
from rorapp.models import Fleet, Game, Legion, Measure
from tests.helpers import complete_voting, create_test_motion


def _pass_motion(
    game: Game,
    resolver: FakeRandomResolver,
    measure_type: str,
    parameters: Dict[str, Any],
    yea: int = 15,
    nay: int = 0,
):
    game.refresh_from_db()
    create_test_motion(
        game,
        votes_yea=yea,
        votes_nay=nay,
        measure_type=measure_type,
        parameters=parameters,
    )
    complete_voting(game)
    tick(game.id, resolver)


def _create_reserve_legions(game: Game, numbers: List[int]) -> List[Legion]:
    return [
        Legion.objects.create(game=game, number=n, recently_raised=False)
        for n in numbers
    ]


@pytest.mark.django_db
def test_legions_and_fleets_are_removed_when_proposal_passes(senate_game: Game, resolver: FakeRandomResolver):
    # Arrange
    game = senate_game
    _create_reserve_legions(game, [1, 2, 3])
    Fleet.objects.create(game=game, number=1, recently_raised=False)

    fleet = Fleet.objects.get(game=game)
    legion_ids = list(Legion.objects.filter(game=game, number__in=[1, 2]).values_list("id", flat=True))

    # Act
    _pass_motion(game, resolver, Measure.Type.DISBAND_FORCES, {
        "legion_ids": legion_ids,
        "fleet_ids": [fleet.id],
    })

    # Assert
    assert list(Legion.objects.filter(game=game, destroyed=False).values_list("number", flat=True)) == [3]
    assert Fleet.objects.filter(game=game, destroyed=False).count() == 0


@pytest.mark.django_db
def test_forces_survive_when_proposal_is_defeated(senate_game: Game, resolver: FakeRandomResolver):
    # Arrange
    game = senate_game
    _create_reserve_legions(game, [1, 2])

    legions = list(Legion.objects.filter(game=game).order_by("number"))
    legion_ids = [l.id for l in legions]

    # Act
    _pass_motion(game, resolver, Measure.Type.DISBAND_FORCES, {
        "legion_ids": legion_ids,
        "fleet_ids": [],
    }, yea=0, nay=15)

    # Assert
    game.refresh_from_db()
    assert Legion.objects.filter(game=game).count() == 2
    defeated = get_defeated_measures(game)
    assert any(
        m.type == Measure.Type.DISBAND_FORCES
        and m.parameters.get("legion_ids") == legion_ids
        and m.parameters.get("fleet_ids") == []
        for m in defeated
    )


@pytest.mark.django_db
def test_disbanded_legions_cannot_be_rebuilt_in_the_same_senate_phase(senate_game: Game, resolver: FakeRandomResolver):
    # Arrange
    game = senate_game
    game.state_treasury = 100
    game.save()
    _create_reserve_legions(game, [1, 2])
    legion_ids = list(Legion.objects.filter(game=game, number__in=[1, 2]).values_list("id", flat=True))
    _pass_motion(game, resolver, Measure.Type.DISBAND_FORCES, {
        "legion_ids": legion_ids,
        "fleet_ids": [],
    })

    # Act
    _pass_motion(game, resolver, Measure.Type.RAISE_FORCES, {
        "legion_count": 2,
        "fleet_count": 0,
    })

    # Assert
    assert list(Legion.objects.filter(game=game, destroyed=False).values_list("number", flat=True)) == [3, 4]


@pytest.mark.django_db
def test_recruitment_restrictions_are_lifted_when_the_senate_phase_ends(senate_game: Game, resolver: FakeRandomResolver):
    # Arrange
    game = senate_game
    game.state_treasury = 100
    game.save()
    _create_reserve_legions(game, [1])
    legion_ids = list(Legion.objects.filter(game=game, number=1).values_list("id", flat=True))
    _pass_motion(game, resolver, Measure.Type.DISBAND_FORCES, {
        "legion_ids": legion_ids,
        "fleet_ids": [],
    })
    _pass_motion(game, resolver, Measure.Type.RAISE_FORCES, {
        "legion_count": 1,
        "fleet_count": 0,
    })

    # Act
    game.refresh_from_db()
    game.sub_phase = Game.SubPhase.END
    game.save()
    tick(game.id, resolver)

    # Assert
    game.refresh_from_db()
    legion_nums, _ = get_disbanded_numbers(game)
    assert legion_nums == []
    assert not Legion.objects.filter(game=game, recently_raised=True).exists()
