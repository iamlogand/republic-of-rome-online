import pytest
from rorapp.classes.random_resolver import FakeRandomResolver
from rorapp.engine import GameEngine
from rorapp.helpers.cold.active_motion import has_active_proposal, get_defeated_measures
from rorapp.models import Faction, Game, Measure, Senator
from tests.helpers import create_test_motion


@pytest.mark.django_db
def test_faction_with_tribune_can_veto_prosecution(
    senate_prosecution_game: Game, resolver: FakeRandomResolver
):
    # Arrange
    game = senate_prosecution_game
    accused = next(
        s
        for s in Senator.objects.filter(game=game, alive=True)
        if s.has_status_item(Senator.StatusItem.CORRUPT)
    )
    create_test_motion(
        game,
        measure_type=Measure.Type.MINOR_PROSECUTION,
        parameters={"accused": accused.id},
    )
    game.prosecutions_remaining = 2
    game.save()
    accused.add_status_item(Senator.StatusItem.ACCUSED)
    accused.save()
    non_censor_faction = next(
        f
        for f in Faction.objects.filter(game=game)
        if not any(s.has_title(Senator.Title.CENSOR) for s in f.senators.all())
    )
    non_censor_faction.cards = ["tribune"]
    non_censor_faction.save()

    # Act
    result = GameEngine.submit_action(
        game.id, non_censor_faction.id, "Veto with tribune", {}, resolver
    )

    # Assert
    assert result.success
    assert not has_active_proposal(game)


@pytest.mark.django_db
def test_vetoed_prosecution_added_to_defeated_proposals(
    senate_prosecution_game: Game, resolver: FakeRandomResolver
):
    # Arrange
    game = senate_prosecution_game
    accused = next(
        s
        for s in Senator.objects.filter(game=game, alive=True)
        if s.has_status_item(Senator.StatusItem.CORRUPT)
    )
    create_test_motion(
        game,
        measure_type=Measure.Type.MINOR_PROSECUTION,
        parameters={"accused": accused.id},
    )
    game.prosecutions_remaining = 2
    game.save()
    accused.add_status_item(Senator.StatusItem.ACCUSED)
    accused.save()
    non_censor_faction = next(
        f
        for f in Faction.objects.filter(game=game)
        if not any(s.has_title(Senator.Title.CENSOR) for s in f.senators.all())
    )
    non_censor_faction.cards = ["tribune"]
    non_censor_faction.save()

    # Act
    GameEngine.submit_action(game.id, non_censor_faction.id, "Veto with tribune", {}, resolver)

    # Assert
    assert len(get_defeated_measures(game)) > 0


@pytest.mark.django_db
def test_vetoed_minor_prosecution_decrements_prosecutions_remaining(
    senate_prosecution_game: Game, resolver: FakeRandomResolver
):
    # Arrange
    game = senate_prosecution_game
    accused = next(
        s
        for s in Senator.objects.filter(game=game, alive=True)
        if s.has_status_item(Senator.StatusItem.CORRUPT)
    )
    create_test_motion(
        game,
        measure_type=Measure.Type.MINOR_PROSECUTION,
        parameters={"accused": accused.id},
    )
    game.prosecutions_remaining = 2
    game.save()
    accused.add_status_item(Senator.StatusItem.ACCUSED)
    accused.save()
    non_censor_faction = next(
        f
        for f in Faction.objects.filter(game=game)
        if not any(s.has_title(Senator.Title.CENSOR) for s in f.senators.all())
    )
    non_censor_faction.cards = ["tribune"]
    non_censor_faction.save()

    # Act
    GameEngine.submit_action(game.id, non_censor_faction.id, "Veto with tribune", {}, resolver)

    # Assert
    game.refresh_from_db()
    assert game.prosecutions_remaining == 0


@pytest.mark.django_db
def test_vetoed_prosecution_clears_accused_status(
    senate_prosecution_game: Game, resolver: FakeRandomResolver
):
    # Arrange
    game = senate_prosecution_game
    accused = next(
        s
        for s in Senator.objects.filter(game=game, alive=True)
        if s.has_status_item(Senator.StatusItem.CORRUPT)
    )
    create_test_motion(
        game,
        measure_type=Measure.Type.MINOR_PROSECUTION,
        parameters={"accused": accused.id},
    )
    game.prosecutions_remaining = 2
    game.save()
    accused.add_status_item(Senator.StatusItem.ACCUSED)
    accused.save()
    non_censor_faction = next(
        f
        for f in Faction.objects.filter(game=game)
        if not any(s.has_title(Senator.Title.CENSOR) for s in f.senators.all())
    )
    non_censor_faction.cards = ["tribune"]
    non_censor_faction.save()

    # Act
    GameEngine.submit_action(game.id, non_censor_faction.id, "Veto with tribune", {}, resolver)

    # Assert
    accused.refresh_from_db()
    assert not accused.has_status_item(Senator.StatusItem.ACCUSED)


@pytest.mark.django_db
def test_veto_of_last_prosecution_ends_prosecution_phase(
    senate_prosecution_game: Game, resolver: FakeRandomResolver
):
    # Arrange
    game = senate_prosecution_game
    accused = next(
        s
        for s in Senator.objects.filter(game=game, alive=True)
        if s.has_status_item(Senator.StatusItem.CORRUPT)
    )
    create_test_motion(
        game,
        measure_type=Measure.Type.MINOR_PROSECUTION,
        parameters={"accused": accused.id},
    )
    game.prosecutions_remaining = 1
    game.save()
    accused.add_status_item(Senator.StatusItem.ACCUSED)
    accused.save()
    non_censor_faction = next(
        f
        for f in Faction.objects.filter(game=game)
        if not any(s.has_title(Senator.Title.CENSOR) for s in f.senators.all())
    )
    non_censor_faction.cards = ["tribune"]
    non_censor_faction.save()

    # Act
    GameEngine.submit_action(game.id, non_censor_faction.id, "Veto with tribune", {}, resolver)

    # Assert
    game.refresh_from_db()
    assert game.sub_phase == Game.SubPhase.OTHER_BUSINESS
