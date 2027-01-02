import pytest

from rorapp.classes.random_resolver import FakeRandomResolver
from rorapp.engine import submit_action
from rorapp.helpers.cold.active_motion import get_defeated_measures, has_active_proposal
from rorapp.helpers.hot.active_motion import get_senator_with_role
from rorapp.models import Faction, Game, Measure, Motion, Senator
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
    motion = create_test_motion(
        game,
        measure_type=Measure.Type.MINOR_PROSECUTION,
        parameters={"accused": accused.id},
    )
    motion.add_senator_role(accused.id, Motion.SenatorRole.ACCUSED)
    motion.save(update_fields=["senator_roles"])
    game.prosecutions_remaining = 2
    game.save()
    non_censor_faction = next(
        f
        for f in Faction.objects.filter(game=game)
        if not any(s.has_title(Senator.Title.CENSOR) for s in f.senators.all())
    )
    non_censor_faction.cards = ["tribune"]
    non_censor_faction.save()

    # Act
    result = submit_action(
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
    motion = create_test_motion(
        game,
        measure_type=Measure.Type.MINOR_PROSECUTION,
        parameters={"accused": accused.id},
    )
    motion.add_senator_role(accused.id, Motion.SenatorRole.ACCUSED)
    motion.save(update_fields=["senator_roles"])
    game.prosecutions_remaining = 2
    game.save()
    non_censor_faction = next(
        f
        for f in Faction.objects.filter(game=game)
        if not any(s.has_title(Senator.Title.CENSOR) for s in f.senators.all())
    )
    non_censor_faction.cards = ["tribune"]
    non_censor_faction.save()

    # Act
    submit_action(game.id, non_censor_faction.id, "Veto with tribune", {}, resolver)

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
    motion = create_test_motion(
        game,
        measure_type=Measure.Type.MINOR_PROSECUTION,
        parameters={"accused": accused.id, "reason": "provincial corruption"},
    )
    motion.add_senator_role(accused.id, Motion.SenatorRole.ACCUSED)
    motion.save(update_fields=["senator_roles"])
    game.prosecutions_remaining = 2
    game.save()
    non_censor_faction = next(
        f
        for f in Faction.objects.filter(game=game)
        if not any(s.has_title(Senator.Title.CENSOR) for s in f.senators.all())
    )
    non_censor_faction.cards = ["tribune"]
    non_censor_faction.save()

    # Act
    submit_action(game.id, non_censor_faction.id, "Veto with tribune", {}, resolver)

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
    motion = create_test_motion(
        game,
        measure_type=Measure.Type.MINOR_PROSECUTION,
        parameters={"accused": accused.id},
    )
    motion.add_senator_role(accused.id, Motion.SenatorRole.ACCUSED)
    motion.save(update_fields=["senator_roles"])
    game.prosecutions_remaining = 2
    game.save()
    non_censor_faction = next(
        f
        for f in Faction.objects.filter(game=game)
        if not any(s.has_title(Senator.Title.CENSOR) for s in f.senators.all())
    )
    non_censor_faction.cards = ["tribune"]
    non_censor_faction.save()

    # Act
    submit_action(game.id, non_censor_faction.id, "Veto with tribune", {}, resolver)

    # Assert
    motion.refresh_from_db()
    assert motion.status == Motion.Status.VETOED
    assert (
        get_senator_with_role([accused], [motion], Motion.SenatorRole.ACCUSED) is None
    )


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
    motion = create_test_motion(
        game,
        measure_type=Measure.Type.MINOR_PROSECUTION,
        parameters={"accused": accused.id},
    )
    motion.add_senator_role(accused.id, Motion.SenatorRole.ACCUSED)
    motion.save(update_fields=["senator_roles"])
    game.prosecutions_remaining = 1
    game.save()
    non_censor_faction = next(
        f
        for f in Faction.objects.filter(game=game)
        if not any(s.has_title(Senator.Title.CENSOR) for s in f.senators.all())
    )
    non_censor_faction.cards = ["tribune"]
    non_censor_faction.save()

    # Act
    submit_action(game.id, non_censor_faction.id, "Veto with tribune", {}, resolver)

    # Assert
    game.refresh_from_db()
    assert game.sub_phase == Game.SubPhase.OTHER_BUSINESS
