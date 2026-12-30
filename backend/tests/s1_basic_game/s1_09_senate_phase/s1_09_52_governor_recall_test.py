import pytest

from rorapp.classes.random_resolver import FakeRandomResolver
from rorapp.effects.helpers.cold.elect_governor import assign_governor
from rorapp.effects.senate_phase_end import SenatePhaseEndEffect
from rorapp.engine import tick
from rorapp.game_state.game_state_snapshot import GameStateSnapshot
from rorapp.helpers.cold.provinces import province_static_fields
from rorapp.models import Faction, Game, Log, Measure, Province, Senator
from tests.helpers import complete_voting, create_test_motion


@pytest.fixture
def seated_governor(basic_game: Game) -> Province:
    game = basic_game
    game.phase = Game.Phase.SENATE
    game.sub_phase = Game.SubPhase.GOVERNOR_ELECTIONS
    game.save()
    senators = list(Senator.objects.filter(game=game, alive=True).order_by("id"))
    presiding = senators[0]
    presiding.add_title(Senator.Title.ROME_CONSUL)
    presiding.add_title(Senator.Title.HRAO)
    presiding.add_title(Senator.Title.PRESIDING_MAGISTRATE)
    presiding.save()
    province = Province.objects.create(
        game=game,
        name="Sicilia",
        developed=False,
        **province_static_fields("Sicilia"),
    )
    assign_governor(province, senators[-1])
    return province


def _presiding_faction(game: Game) -> Faction:
    senator = Senator.objects.get(
        game=game, titles__contains=Senator.Title.PRESIDING_MAGISTRATE.value
    )
    assert senator.faction is not None
    return senator.faction


def _end_the_senate_phase(game: Game, resolver: FakeRandomResolver) -> None:
    SenatePhaseEndEffect.execute(game.id, GameStateSnapshot(game.id), resolver)


@pytest.mark.django_db
def test_electing_a_replacement_brings_the_governor_home(
    seated_governor: Province, resolver: FakeRandomResolver
):
    # Arrange
    game = seated_governor.game
    sitting = seated_governor.governor
    assert sitting is not None
    _end_the_senate_phase(game, resolver)
    game.refresh_from_db()
    game.phase = Game.Phase.SENATE
    game.sub_phase = Game.SubPhase.GOVERNOR_ELECTIONS
    game.save()
    tick(game.id)
    faction = _presiding_faction(game)
    replacement = next(
        s
        for s in Senator.objects.filter(game=game, faction=faction, alive=True)
        if not s.has_title(Senator.Title.PRESIDING_MAGISTRATE)
    )

    # Act
    create_test_motion(
        game,
        votes_yea=15,
        measure_type=Measure.Type.ELECT_GOVERNOR,
        parameters={"province": seated_governor.id, "senator": replacement.id},
    )
    complete_voting(game)
    tick(game.id, resolver)

    # Assert
    seated_governor.refresh_from_db()
    sitting.refresh_from_db()
    replacement.refresh_from_db()
    assert seated_governor.governor_id == replacement.id
    assert sitting.location == "Rome"
    assert replacement.location == "Sicilia"
    assert Log.objects.filter(
        game=game,
        text=f"{sitting.display_name} was recalled from Sicilia and returned to Rome.",
    ).exists()


@pytest.mark.django_db
def test_the_sitting_governor_is_not_offered_as_his_own_replacement(
    seated_governor: Province, resolver: FakeRandomResolver
):
    # Arrange
    game = seated_governor.game
    sitting = seated_governor.governor
    assert sitting is not None
    _end_the_senate_phase(game, resolver)
    game.refresh_from_db()
    game.phase = Game.Phase.SENATE
    game.sub_phase = Game.SubPhase.OTHER_BUSINESS
    game.save()
    execute_effects_and_manage_actions(game.id)

    # Act
    schema = NominateGovernorAction().get_schema(
        GameStateSnapshot(game.id), _presiding_faction(game).id
    )

    # Assert
    assert sitting.id not in _option_ids(schema, "Governor")


@pytest.mark.django_db
def test_a_rebel_governor_may_not_be_recalled(seated_governor: Province):
    # Arrange
    game = seated_governor.game
    seated_governor.recently_elected = False
    seated_governor.save()
    governor = seated_governor.governor
    assert governor is not None
    governor.rebel = True
    governor.save()
    execute_effects_and_manage_actions(game.id)

    # Act
    schema = NominateGovernorAction().get_schema(
        GameStateSnapshot(game.id), _presiding_faction(game).id
    )

    # Assert
    assert schema == []
