import pytest

from rorapp.classes.random_resolver import FakeRandomResolver
from rorapp.engine import tick
from rorapp.game_state.game_state_projection import GameStateProjection
from rorapp.game_state.game_state_snapshot import GameStateSnapshot
from rorapp.helpers.hot.censor_candidates import get_eligible_censor_candidates
from rorapp.measures.elect_censor import ElectCensorMeasure
from rorapp.models import Game, Measure, Senator
from tests.helpers import complete_voting, create_test_motion


@pytest.mark.django_db
def test_censor_elected(senate_censor_game: Game, resolver: FakeRandomResolver):
    # Arrange
    game = senate_censor_game
    senators = list(Senator.objects.filter(game=game, alive=True))
    julius = senators[0]
    cornelius = senators[1]
    cornelius.add_title(Senator.Title.PRIOR_CONSUL)
    cornelius.save()
    senators[2].add_status_item(Senator.StatusItem.MAJOR_CORRUPT)
    senators[2].save()

    create_test_motion(
        game,
        votes_yea=15,
        measure_type=Measure.Type.ELECT_CENSOR,
        parameters={"senator": cornelius.id},
    )
    complete_voting(game)

    # Act
    tick(game.id, resolver)

    # Assert
    cornelius.refresh_from_db()
    assert cornelius.has_title(Senator.Title.CENSOR)
    assert cornelius.has_title(Senator.Title.PRESIDING_MAGISTRATE)
    julius.refresh_from_db()
    assert not julius.has_title(Senator.Title.PRESIDING_MAGISTRATE)
    game.refresh_from_db()
    assert game.sub_phase == Game.SubPhase.PROSECUTION


@pytest.mark.django_db
def test_censor_election_defeated(senate_censor_game: Game, resolver: FakeRandomResolver):
    # Arrange
    game = senate_censor_game
    senators = list(Senator.objects.filter(game=game, alive=True))
    cornelius = senators[1]
    cornelius.add_title(Senator.Title.PRIOR_CONSUL)
    cornelius.save()
    senators[2].add_title(Senator.Title.PRIOR_CONSUL)
    senators[2].save()

    create_test_motion(
        game,
        votes_nay=15,
        measure_type=Measure.Type.ELECT_CENSOR,
        parameters={"senator": cornelius.id},
    )
    complete_voting(game)

    # Act
    tick(game.id, resolver)

    # Assert
    cornelius.refresh_from_db()
    assert not cornelius.has_title(Senator.Title.CENSOR)
    senators[2].refresh_from_db()
    assert senators[2].has_title(Senator.Title.CENSOR)


@pytest.mark.django_db
def test_censor_appointed_when_one_prior_consul_eligible(senate_censor_game: Game, resolver: FakeRandomResolver):
    # Arrange
    game = senate_censor_game
    senators = list(Senator.objects.filter(game=game, alive=True))
    cornelius = senators[1]
    cornelius.add_title(Senator.Title.PRIOR_CONSUL)
    cornelius.save()
    senators[2].add_status_item(Senator.StatusItem.MAJOR_CORRUPT)
    senators[2].save()

    # Act
    tick(game.id, resolver)

    # Assert
    cornelius.refresh_from_db()
    assert cornelius.has_title(Senator.Title.CENSOR)
    assert cornelius.has_title(Senator.Title.PRESIDING_MAGISTRATE)
    game.refresh_from_db()
    assert game.sub_phase == Game.SubPhase.PROSECUTION


@pytest.mark.django_db
def test_no_prior_consuls_falls_back_to_all_senators(senate_censor_game: Game):
    # Arrange
    game = senate_censor_game
    all_senators = list(Senator.objects.filter(game=game, alive=True))

    # Act
    candidates, is_fallback = get_eligible_censor_candidates(all_senators)

    # Assert
    assert is_fallback
    assert len(candidates) > 1


MAJOR_OFFICES_EXCEPT_CENSOR = [
    Senator.Title.ROME_CONSUL,
    Senator.Title.FIELD_CONSUL,
    Senator.Title.DICTATOR,
    Senator.Title.MASTER_OF_HORSE,
]


@pytest.mark.django_db
@pytest.mark.parametrize("office", MAJOR_OFFICES_EXCEPT_CENSOR)
@pytest.mark.parametrize("prior_consuls", [0, 2])
def test_major_office_holder_cannot_be_nominated_as_censor(
    senate_censor_game: Game,
    resolver: FakeRandomResolver,
    office: Senator.Title,
    prior_consuls: int,
):
    # Arrange
    game = senate_censor_game
    senators = list(Senator.objects.filter(game=game, alive=True))
    for senator in senators[1 : 1 + prior_consuls]:
        senator.add_title(Senator.Title.PRIOR_CONSUL)
        senator.save()
    office_holder = senators[3]
    office_holder.add_title(Senator.Title.PRIOR_CONSUL)
    office_holder.add_title(office)
    office_holder.save()

    # Act
    tick(game.id, resolver)

    # Assert
    game.refresh_from_db()
    assert game.sub_phase == Game.SubPhase.CENSOR_ELECTION
    options = {
        o["id"]: o
        for o in ElectCensorMeasure.get_options(
            GameStateProjection(GameStateSnapshot(game.id))
        )["senator"]
    }
    assert not options[office_holder.id]["available"]
    assert options[office_holder.id]["reasons"]
    assert options[senators[1].id]["available"]


@pytest.mark.django_db
@pytest.mark.parametrize("office", MAJOR_OFFICES_EXCEPT_CENSOR)
def test_major_office_holder_not_automatically_appointed_censor(
    senate_censor_game: Game, resolver: FakeRandomResolver, office: Senator.Title
):
    # Arrange
    game = senate_censor_game
    office_holder = Senator.objects.filter(game=game, alive=True)[1]
    office_holder.add_title(Senator.Title.PRIOR_CONSUL)
    office_holder.add_title(office)
    office_holder.save()

    # Act
    tick(game.id, resolver)

    # Assert
    office_holder.refresh_from_db()
    assert not office_holder.has_title(Senator.Title.CENSOR)
    game.refresh_from_db()
    assert game.sub_phase == Game.SubPhase.CENSOR_ELECTION


@pytest.mark.django_db
def test_censor_election_open_to_office_holders_when_nobody_else_is_in_rome(
    senate_censor_game: Game,
):
    # Arrange
    game = senate_censor_game
    Senator.objects.filter(game=game).exclude(
        titles__contains=Senator.Title.ROME_CONSUL.value
    ).update(location="Sicilia")

    # Act
    candidates, is_fallback = get_eligible_censor_candidates(
        Senator.objects.filter(game=game)
    )

    # Assert
    assert is_fallback
    assert [c.has_title(Senator.Title.ROME_CONSUL) for c in candidates] == [True]
