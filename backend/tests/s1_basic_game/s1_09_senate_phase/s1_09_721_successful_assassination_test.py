import pytest
from rorapp.classes.random_resolver import FakeRandomResolver
from rorapp.effects.meta.effect_executor import execute_effects_and_manage_actions
from rorapp.helpers.active_motion import (
    get_current_description,
    has_active_proposal,
    has_unavailable_proposal,
)
from rorapp.models import Game, Measure, Senator
from tests.helpers import create_test_motion


def _setup_resolve(
    game: Game,
    assassin: Senator,
    target: Senator,
    roll_result: int,
    interrupted_sub_phase: str = Game.SubPhase.OTHER_BUSINESS,
):
    game.phase = Game.Phase.SENATE
    game.sub_phase = Game.SubPhase.ASSASSINATION_RESOLUTION
    game.assassination_roll_result = roll_result
    game.assassination_roll_modifier = 0
    game.bodyguard_rerolls_remaining = 0
    game.interrupted_sub_phase = interrupted_sub_phase
    game.save()
    assassin.add_status_item(Senator.StatusItem.ASSASSIN)
    assassin.save()
    target.add_status_item(Senator.StatusItem.ASSASSINATION_TARGET)
    target.save()


@pytest.mark.django_db
def test_successful_assassination_kills_target(
    senate_game: Game, resolver: FakeRandomResolver
):
    # Arrange
    game = senate_game
    cornelius = Senator.objects.get(game=game, family_name="Cornelius")
    claudius = Senator.objects.get(game=game, family_name="Claudius")
    _setup_resolve(game, cornelius, claudius, roll_result=5)

    # Act
    execute_effects_and_manage_actions(game.id, resolver)

    # Assert
    claudius.refresh_from_db()
    assert not claudius.alive


@pytest.mark.django_db
def test_pm_title_transfers_to_hrao_when_pm_is_killed(
    basic_game: Game, resolver: FakeRandomResolver
):
    # Arrange
    game = basic_game
    game.phase = Game.Phase.SENATE
    game.sub_phase = Game.SubPhase.ASSASSINATION_RESOLUTION
    game.assassination_roll_result = 5
    game.assassination_roll_modifier = 0
    game.bodyguard_rerolls_remaining = 0
    game.interrupted_sub_phase = Game.SubPhase.OTHER_BUSINESS
    game.save()
    cornelius = Senator.objects.get(game=game, family_name="Cornelius")
    claudius = Senator.objects.get(game=game, family_name="Claudius")
    claudius.add_title(Senator.Title.ROME_CONSUL)
    claudius.add_title(Senator.Title.PRESIDING_MAGISTRATE)
    claudius.add_title(Senator.Title.HRAO)
    claudius.save()
    cornelius.add_status_item(Senator.StatusItem.ASSASSIN)
    cornelius.save()
    claudius.add_status_item(Senator.StatusItem.ASSASSINATION_TARGET)
    claudius.save()

    # Act
    execute_effects_and_manage_actions(game.id, resolver)

    # Assert
    claudius.refresh_from_db()
    cornelius.refresh_from_db()
    assert not claudius.alive
    assert cornelius.has_title(Senator.Title.PRESIDING_MAGISTRATE)


@pytest.mark.django_db
def test_killing_consul_nominee_clears_proposal(
    senate_game: Game, resolver: FakeRandomResolver
):
    # Arrange
    game = senate_game
    create_test_motion(game)
    game.interrupted_sub_phase = Game.SubPhase.CONSULAR_ELECTION
    game.save()
    cornelius = Senator.objects.get(game=game, family_name="Cornelius")
    claudius = Senator.objects.get(game=game, family_name="Claudius")
    claudius.add_status_item(Senator.StatusItem.NAMED_IN_PROPOSAL)
    claudius.save()
    _setup_resolve(
        game,
        cornelius,
        claudius,
        roll_result=5,
        interrupted_sub_phase=Game.SubPhase.CONSULAR_ELECTION,
    )

    # Act
    execute_effects_and_manage_actions(game.id, resolver)

    # Assert
    assert not has_active_proposal(game)
    game.refresh_from_db()
    assert game.sub_phase == Game.SubPhase.CONSULAR_ELECTION


@pytest.mark.django_db
def test_killing_prosecutor_clears_proposal_and_decrements_count(
    senate_game: Game, resolver: FakeRandomResolver
):
    # Arrange
    game = senate_game
    game.prosecutions_remaining = 2
    game.interrupted_sub_phase = Game.SubPhase.PROSECUTION
    game.save()
    create_test_motion(game)
    cornelius = Senator.objects.get(game=game, family_name="Cornelius")
    claudius = Senator.objects.get(game=game, family_name="Claudius")
    claudius.add_status_item(Senator.StatusItem.NAMED_IN_PROPOSAL)
    claudius.save()
    fabius = Senator.objects.get(game=game, family_name="Fabius")
    fabius.add_title(Senator.Title.CENSOR)
    fabius.save()
    _setup_resolve(
        game,
        cornelius,
        claudius,
        roll_result=5,
        interrupted_sub_phase=Game.SubPhase.PROSECUTION,
    )

    # Act
    execute_effects_and_manage_actions(game.id, resolver)

    # Assert
    assert not has_active_proposal(game)
    game.refresh_from_db()
    assert game.prosecutions_remaining == 1
    assert game.sub_phase == Game.SubPhase.PROSECUTION


@pytest.mark.django_db
def test_killing_concession_recipient_clears_proposal_and_blocks_reproposal(
    senate_game: Game, resolver: FakeRandomResolver
):
    # Arrange
    game = senate_game
    cornelius = Senator.objects.get(game=game, family_name="Cornelius")
    claudius = Senator.objects.get(game=game, family_name="Claudius")
    game.interrupted_sub_phase = Game.SubPhase.OTHER_BUSINESS
    game.save()
    create_test_motion(
        game,
        measure_type=Measure.Type.AWARD_CONCESSION,
        parameters={"concession": "Grain Concession", "senator": claudius.id},
    )
    claudius.add_status_item(Senator.StatusItem.NAMED_IN_PROPOSAL)
    claudius.save()
    _setup_resolve(
        game,
        cornelius,
        claudius,
        roll_result=5,
        interrupted_sub_phase=Game.SubPhase.OTHER_BUSINESS,
    )

    # Act
    execute_effects_and_manage_actions(game.id, resolver)

    # Assert
    assert not has_active_proposal(game)
    assert has_unavailable_proposal(game, Measure.Type.AWARD_CONCESSION)


@pytest.mark.django_db
def test_land_bill_proposal_not_cleared_when_sponsor_killed(
    senate_game: Game, resolver: FakeRandomResolver
):
    # Arrange
    game = senate_game
    cornelius = Senator.objects.get(game=game, family_name="Cornelius")
    claudius = Senator.objects.get(game=game, family_name="Claudius")
    game.interrupted_sub_phase = Game.SubPhase.OTHER_BUSINESS
    game.save()
    create_test_motion(
        game,
        measure_type=Measure.Type.PASS_LAND_BILL,
    )
    claudius.add_status_item(Senator.StatusItem.NAMED_IN_PROPOSAL)
    claudius.save()
    _setup_resolve(
        game,
        cornelius,
        claudius,
        roll_result=5,
        interrupted_sub_phase=Game.SubPhase.OTHER_BUSINESS,
    )

    # Act
    execute_effects_and_manage_actions(game.id, resolver)

    # Assert
    assert has_active_proposal(game)


@pytest.mark.django_db
def test_killing_senator_not_named_in_proposal_has_no_proposal_consequence(
    senate_game: Game, resolver: FakeRandomResolver
):
    # Arrange
    game = senate_game
    game.interrupted_sub_phase = Game.SubPhase.OTHER_BUSINESS
    game.save()
    create_test_motion(game)
    cornelius = Senator.objects.get(game=game, family_name="Cornelius")
    claudius = Senator.objects.get(game=game, family_name="Claudius")
    _setup_resolve(
        game,
        cornelius,
        claudius,
        roll_result=5,
        interrupted_sub_phase=Game.SubPhase.OTHER_BUSINESS,
    )

    # Act
    execute_effects_and_manage_actions(game.id, resolver)

    # Assert
    assert has_active_proposal(game)


@pytest.mark.django_db
def test_killing_censor_during_prosecution_cancels_all_prosecutions(
    senate_game: Game, resolver: FakeRandomResolver
):
    # Arrange
    game = senate_game
    game.prosecutions_remaining = 2
    game.save()
    create_test_motion(game)
    cornelius = Senator.objects.get(game=game, family_name="Cornelius")
    claudius = Senator.objects.get(game=game, family_name="Claudius")
    claudius.add_title(Senator.Title.CENSOR)
    claudius.save()
    _setup_resolve(
        game,
        cornelius,
        claudius,
        roll_result=5,
        interrupted_sub_phase=Game.SubPhase.PROSECUTION,
    )

    # Act
    execute_effects_and_manage_actions(game.id, resolver)

    # Assert
    assert not has_active_proposal(game)
    game.refresh_from_db()
    assert game.prosecutions_remaining == 0
    assert game.sub_phase == Game.SubPhase.OTHER_BUSINESS


@pytest.mark.django_db
def test_killing_incoming_consul_makes_survivor_rome_consul(
    senate_game: Game, resolver: FakeRandomResolver
):
    # Arrange
    game = senate_game
    cornelius = Senator.objects.get(game=game, family_name="Cornelius")
    claudius = Senator.objects.get(game=game, family_name="Claudius")
    fabius = Senator.objects.get(game=game, family_name="Fabius")
    claudius.add_status_item(Senator.StatusItem.INCOMING_CONSUL)
    claudius.save()
    fabius.add_status_item(Senator.StatusItem.INCOMING_CONSUL)
    fabius.save()
    _setup_resolve(
        game,
        cornelius,
        claudius,
        roll_result=5,
        interrupted_sub_phase=Game.SubPhase.CONSULAR_ELECTION,
    )

    # Act
    execute_effects_and_manage_actions(game.id, resolver)

    # Assert
    claudius.refresh_from_db()
    fabius.refresh_from_db()
    game.refresh_from_db()
    assert not claudius.alive
    assert fabius.has_title(Senator.Title.ROME_CONSUL)
    assert fabius.has_title(Senator.Title.PRESIDING_MAGISTRATE)
    assert not fabius.has_status_item(Senator.StatusItem.INCOMING_CONSUL)
