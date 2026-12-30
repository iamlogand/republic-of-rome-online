import pytest

from rorapp.actions.vote_call_faction import CallFactionToVoteAction
from rorapp.classes.random_resolver import FakeRandomResolver
from rorapp.engine import execute_action, tick
from rorapp.game_state.game_state_snapshot import GameStateSnapshot
from rorapp.models import AvailableAction, Faction, Game, Motion, Senator
from tests.helpers import create_test_motion


@pytest.mark.django_db
def test_vote_call_faction_creates_action_for_each_uncalled_faction(basic_game: Game):
    # Arrange
    game = basic_game
    game.phase = Game.Phase.SENATE
    game.sub_phase = Game.SubPhase.OTHER_BUSINESS
    game.save()

    factions = list(Faction.objects.filter(game=game))
    presiding_faction = factions[0]
    callable_faction_1 = factions[1]
    callable_faction_2 = factions[2]

    presiding_magistrate = Senator.objects.filter(
        game=game, faction=presiding_faction
    ).first()
    assert presiding_magistrate
    presiding_magistrate.add_title(Senator.Title.PRESIDING_MAGISTRATE)
    presiding_magistrate.save()

    motion = create_test_motion(game)
    motion.faction_abstain(callable_faction_2.id, [])
    motion.save(update_fields=["faction_voting_states"])
    snapshot = GameStateSnapshot(game.id)
    action = CallFactionToVoteAction

    # Act
    result = action.get_schema(snapshot, presiding_faction)

    # Assert
    assert isinstance(result, list)
    assert len(result) == 1
    available_action = result[0]
    assert available_action.base_name == "Call faction to vote"
    assert (
        available_action.variant_name
        == f"Call {callable_faction_1.display_name} to vote"
    )
    assert available_action.field_descriptors == []
    assert available_action.context == {"target_faction_id": callable_faction_1.id}


@pytest.mark.django_db
def test_vote_call_faction_executes_and_marks_faction_called(basic_game: Game):
    # Arrange
    game = basic_game
    game.phase = Game.Phase.SENATE
    game.sub_phase = Game.SubPhase.OTHER_BUSINESS
    game.save()
    factions = list(Faction.objects.filter(game=game))
    target_faction = factions[1]

    presiding_magistrate = Senator.objects.filter(
        game=game, faction=factions[0]
    ).first()
    assert presiding_magistrate
    presiding_magistrate.add_title(Senator.Title.PRESIDING_MAGISTRATE)
    presiding_magistrate.save()

    create_test_motion(game)

    selection = {"target_faction_id": str(target_faction.id)}

    # Act
    result = execute_action(
        game.id,
        factions[0].id,
        "Call faction to vote",
        selection,
        FakeRandomResolver(),
    )

    # Assert
    assert result.success
    motion = Motion.objects.get(game=game, status=Motion.Status.VOTING)
    assert motion.is_faction_called_to_vote(target_faction.id)


@pytest.mark.django_db
def test_vote_call_faction_returns_no_actions_when_all_factions_done(basic_game: Game):
    # Arrange
    game = basic_game
    game.phase = Game.Phase.SENATE
    game.sub_phase = Game.SubPhase.OTHER_BUSINESS
    game.save()

    factions = list(Faction.objects.filter(game=game))
    presiding_faction = factions[0]

    presiding_magistrate = Senator.objects.filter(
        game=game, faction=presiding_faction
    ).first()
    assert presiding_magistrate
    presiding_magistrate.add_title(Senator.Title.PRESIDING_MAGISTRATE)
    presiding_magistrate.save()

    motion = create_test_motion(game)
    for faction in factions[1:]:
        motion.faction_abstain(faction.id, [])
    motion.save(update_fields=["faction_voting_states"])
    snapshot = GameStateSnapshot(game.id)
    action = CallFactionToVoteAction

    # Act
    result = action.get_schema(snapshot, presiding_faction)

    # Assert
    assert result == []


@pytest.mark.django_db
def test_vote_actions_available_when_faction_called_to_vote(basic_game: Game):
    # Arrange
    game = basic_game
    game.phase = Game.Phase.SENATE
    game.save()
    motion = create_test_motion(game)
    faction: Faction = game.factions.get(position=1)

    motion.call_faction_to_vote(faction.id)
    motion.save(update_fields=["faction_voting_states"])
    # Act
    tick(game.id)

    # Assert
    action_names = [a.name for a in AvailableAction.objects.filter(game=game)]
    assert "Vote yea" in action_names
    assert "Vote nay" in action_names
    assert "Abstain" in action_names
