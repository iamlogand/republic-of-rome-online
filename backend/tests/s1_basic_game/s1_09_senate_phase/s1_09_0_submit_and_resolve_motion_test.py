import pytest
from rorapp.actions.meta.action_manager import manage_actions
from rorapp.actions.submit_motion import SubmitMotionAction
from rorapp.actions.vote_call_faction import CallFactionToVoteAction
from rorapp.actions.vote_yea import VoteYeaAction
from rorapp.classes.faction_status_item import FactionStatusItem
from rorapp.classes.random_resolver import FakeRandomResolver
from rorapp.effects.resolve_motion import ResolveMotionEffect
from rorapp.game_state.game_state_snapshot import GameStateSnapshot
from rorapp.helpers.active_motion import (
    get_current_description,
    get_defeated_proposals,
    get_voting_motion,
    has_active_proposal,
)
from rorapp.helpers.submit_motion_helper import submit_motion_for_voting
from rorapp.measures.meta.pipeline import run_pipeline
from rorapp.models import AvailableAction, Faction, Game, Log, Measure, Motion, Senator
from tests.helpers import create_test_motion


def _build_consul_motion(
    game: Game, proposed_via_tribune: bool = False, owner_id: int | None = None
) -> Motion:
    """Create a BUILDING motion with an elect consuls measure."""
    if owner_id is None:
        cornelius = Senator.objects.get(game=game, family_name="Cornelius")
        assert cornelius.faction_id is not None
        owner_id = cornelius.faction_id
    motion = Motion.objects.create(
        game=game,
        status=Motion.Status.BUILDING,
        owner_id=owner_id,
        proposed_via_tribune=proposed_via_tribune,
    )
    fabius = Senator.objects.get(game=game, family_name="Fabius")
    julius = Senator.objects.get(game=game, family_name="Julius")
    Measure.objects.create(
        motion=motion,
        type=Measure.Type.ELECT_CONSULS,
        position=0,
        parameters={"consul_1": fabius.id, "consul_2": julius.id},
    )
    run_pipeline(motion)
    return motion


def _submit_motion(game: Game, motion: Motion) -> None:
    """Submit a motion for voting using the helper."""
    faction = Faction.objects.get(id=motion.owner_id)
    success, error = submit_motion_for_voting(game.id, motion, faction)
    assert success, error


def _simulate_all_factions_voted_yea(game: Game) -> None:
    factions = list(Faction.objects.filter(game=game))
    for faction in factions:
        faction.add_status_item(FactionStatusItem.DONE)
        faction.save()
    motion = get_voting_motion(game)
    assert motion is not None
    motion.vote_modifiers["popular_appeal_yea"] = 10
    motion.save()


def _simulate_all_factions_voted_nay(game: Game) -> None:
    factions = list(Faction.objects.filter(game=game))
    for faction in factions:
        faction.add_status_item(FactionStatusItem.DONE)
        faction.save()
    motion = get_voting_motion(game)
    assert motion is not None
    motion.vote_modifiers["accused_influence_nay"] = 10
    motion.save()


# --- Motion stays BUILDING until a voting action is taken ---


@pytest.mark.django_db
def test_motion_stays_building_with_valid_measures(
    senate_consular_election_game: Game,
):
    # Arrange
    game = senate_consular_election_game
    motion = _build_consul_motion(game)

    # Act — measures are valid but no voting action taken
    motion.refresh_from_db()

    # Assert — motion remains BUILDING, not auto-submitted
    assert motion.status == Motion.Status.BUILDING
    assert not has_active_proposal(game)


@pytest.mark.django_db
def test_voting_actions_available_with_building_motion(
    senate_consular_election_game: Game,
):
    # Arrange
    game = senate_consular_election_game
    motion = _build_consul_motion(game)
    snapshot = GameStateSnapshot(game.id)

    # Act
    call_result = CallFactionToVoteAction().is_allowed(snapshot, motion.owner_id)
    vote_result = VoteYeaAction().is_allowed(snapshot, motion.owner_id)

    # Assert — PM sees voting actions even though motion is still BUILDING
    assert call_result is not None
    assert vote_result is not None


@pytest.mark.django_db
def test_call_faction_to_vote_auto_submits_building_motion(
    senate_consular_election_game: Game,
):
    # Arrange
    game = senate_consular_election_game
    motion = _build_consul_motion(game)
    other_faction = (
        Faction.objects.filter(game=game).exclude(id=motion.owner_id).first()
    )
    assert other_faction is not None

    # Act
    result = CallFactionToVoteAction().execute(
        game.id,
        motion.owner_id,
        {"target_faction_id": other_faction.id},
        FakeRandomResolver(),
    )

    # Assert — motion submitted and faction called
    assert result.success
    motion.refresh_from_db()
    assert motion.status == Motion.Status.VOTING
    game.refresh_from_db()
    assert has_active_proposal(game)


# --- PM motion flow (explicit submit via helper) ---


@pytest.mark.django_db
def test_pm_submit_motion(senate_consular_election_game: Game):
    # Arrange
    game = senate_consular_election_game
    motion = _build_consul_motion(game)
    faction = Faction.objects.get(id=motion.owner_id)

    # Act
    success, error = submit_motion_for_voting(game.id, motion, faction)

    # Assert
    assert success
    game.refresh_from_db()
    desc = get_current_description(game)
    assert desc is not None
    assert "Fabius" in desc
    assert "Julius" in desc
    motion.refresh_from_db()
    assert motion.status == Motion.Status.VOTING

    # Verify voting actions become available after manage_actions
    manage_actions(game.id)
    actions = list(AvailableAction.objects.filter(game=game))
    action_names = [a.base_name for a in actions]
    assert "Call faction to vote" in action_names or "Vote yea" in action_names, (
        f"Expected voting actions, got: {action_names}"
    )

    fabius = Senator.objects.get(game=game, family_name="Fabius")
    julius = Senator.objects.get(game=game, family_name="Julius")
    assert fabius.has_status_item(Senator.StatusItem.NAMED_IN_PROPOSAL)
    assert julius.has_status_item(Senator.StatusItem.NAMED_IN_PROPOSAL)


@pytest.mark.django_db
def test_submit_action_not_allowed_for_pm_motion(
    senate_consular_election_game: Game,
):
    # Arrange
    game = senate_consular_election_game
    motion = _build_consul_motion(game)
    snapshot = GameStateSnapshot(game.id)
    action = SubmitMotionAction()

    # Act
    result = action.is_allowed(snapshot, motion.owner_id)

    # Assert — PM motions should not use SubmitMotionAction
    assert result is None


# --- Tribune motion flow (explicit SubmitMotionAction) ---


@pytest.mark.django_db
def test_submit_tribune_motion(senate_consular_election_game: Game):
    # Arrange
    game = senate_consular_election_game
    cornelius = Senator.objects.get(game=game, family_name="Cornelius")
    assert cornelius.faction_id is not None
    pm_faction = Faction.objects.get(id=cornelius.faction_id)
    tribune_faction = (
        Faction.objects.filter(game=game).exclude(id=pm_faction.id).first()
    )
    assert tribune_faction is not None
    tribune_faction.add_status_item(FactionStatusItem.PLAYED_TRIBUNE)
    tribune_faction.save()

    motion = _build_consul_motion(
        game, proposed_via_tribune=True, owner_id=tribune_faction.id
    )
    action = SubmitMotionAction()

    # Act
    result = action.execute(
        game.id, tribune_faction.id, {}, FakeRandomResolver()
    )

    # Assert
    assert result.success
    game.refresh_from_db()
    desc = get_current_description(game)
    assert desc is not None
    assert "Fabius" in desc
    assert "Julius" in desc
    motion.refresh_from_db()
    assert motion.status == Motion.Status.VOTING

    tribune_faction.refresh_from_db()
    assert not tribune_faction.has_status_item(FactionStatusItem.PLAYED_TRIBUNE)
    assert tribune_faction.has_status_item(FactionStatusItem.PROPOSED_VIA_TRIBUNE)

    logs = Log.objects.filter(game=game)
    assert any("tribune" in log.text.lower() for log in logs)


@pytest.mark.django_db
def test_submit_tribune_motion_is_allowed(senate_consular_election_game: Game):
    # Arrange
    game = senate_consular_election_game
    cornelius = Senator.objects.get(game=game, family_name="Cornelius")
    assert cornelius.faction_id is not None
    pm_faction = Faction.objects.get(id=cornelius.faction_id)
    tribune_faction = (
        Faction.objects.filter(game=game).exclude(id=pm_faction.id).first()
    )
    assert tribune_faction is not None
    motion = _build_consul_motion(
        game, proposed_via_tribune=True, owner_id=tribune_faction.id
    )
    snapshot = GameStateSnapshot(game.id)
    action = SubmitMotionAction()

    # Act
    result = action.is_allowed(snapshot, tribune_faction.id)

    # Assert
    assert result is not None


@pytest.mark.django_db
def test_submit_motion_not_allowed_without_motion(
    senate_consular_election_game: Game,
):
    # Arrange
    game = senate_consular_election_game
    cornelius = Senator.objects.get(game=game, family_name="Cornelius")
    assert cornelius.faction_id is not None
    snapshot = GameStateSnapshot(game.id)
    action = SubmitMotionAction()

    # Act
    result = action.is_allowed(snapshot, cornelius.faction_id)

    # Assert
    assert result is None


# --- Resolve motion ---


@pytest.mark.django_db
def test_resolve_motion_passed(senate_consular_election_game: Game):
    # Arrange
    game = senate_consular_election_game
    motion = _build_consul_motion(game)
    _submit_motion(game, motion)
    game.refresh_from_db()
    _simulate_all_factions_voted_yea(game)

    # Act
    effect = ResolveMotionEffect()
    snapshot = GameStateSnapshot(game.id)
    assert effect.validate(snapshot)
    effect.execute(game.id, FakeRandomResolver())

    # Assert
    motion.refresh_from_db()
    assert motion.status == Motion.Status.PASSED
    fabius = Senator.objects.get(game=game, family_name="Fabius")
    julius = Senator.objects.get(game=game, family_name="Julius")
    assert fabius.has_status_item(Senator.StatusItem.INCOMING_CONSUL)
    assert julius.has_status_item(Senator.StatusItem.INCOMING_CONSUL)

    logs = Log.objects.filter(game=game)
    assert any("passed" in log.text.lower() for log in logs)


@pytest.mark.django_db
def test_resolve_motion_rejected(senate_consular_election_game: Game):
    # Arrange
    game = senate_consular_election_game
    motion = _build_consul_motion(game)
    _submit_motion(game, motion)
    game.refresh_from_db()
    _simulate_all_factions_voted_nay(game)

    # Act
    effect = ResolveMotionEffect()
    snapshot = GameStateSnapshot(game.id)
    assert effect.validate(snapshot)
    effect.execute(game.id, FakeRandomResolver())

    # Assert
    motion.refresh_from_db()
    assert motion.status == Motion.Status.REJECTED
    game.refresh_from_db()
    defeated = get_defeated_proposals(game)
    assert len(defeated) > 0

    fabius = Senator.objects.get(game=game, family_name="Fabius")
    julius = Senator.objects.get(game=game, family_name="Julius")
    from rorapp.helpers.active_motion import has_single_measure_proposal
    assert has_single_measure_proposal(
        defeated,
        Measure.Type.ELECT_CONSULS,
        {"consul_1": min(fabius.id, julius.id), "consul_2": max(fabius.id, julius.id)},
    )
    assert not fabius.has_status_item(Senator.StatusItem.INCOMING_CONSUL)
    assert not julius.has_status_item(Senator.StatusItem.INCOMING_CONSUL)


@pytest.mark.django_db
def test_defeated_proposal_blocks_resubmission(
    senate_consular_election_game: Game,
):
    # Arrange — first submission and rejection
    game = senate_consular_election_game
    motion = _build_consul_motion(game)
    _submit_motion(game, motion)
    game.refresh_from_db()
    _simulate_all_factions_voted_nay(game)
    ResolveMotionEffect().execute(game.id, FakeRandomResolver())

    # Arrange — second motion with same parameters
    game.refresh_from_db()
    motion2 = _build_consul_motion(game)
    faction = Faction.objects.get(id=motion2.owner_id)

    # Act
    success, error = submit_motion_for_voting(game.id, motion2, faction)

    # Assert
    assert not success
    assert "invalid measures" in error.lower() or "previously rejected" in error.lower()


@pytest.mark.django_db
def test_resolve_clears_sub_phase_proposals_on_pass(
    senate_consular_election_game: Game,
):
    # Arrange
    game = senate_consular_election_game
    create_test_motion(game, status=Motion.Status.REJECTED)
    motion = _build_consul_motion(game)
    _submit_motion(game, motion)
    game.refresh_from_db()
    _simulate_all_factions_voted_yea(game)

    # Act
    ResolveMotionEffect().execute(game.id, FakeRandomResolver())

    # Assert
    game.refresh_from_db()
    assert get_defeated_proposals(game) == []
