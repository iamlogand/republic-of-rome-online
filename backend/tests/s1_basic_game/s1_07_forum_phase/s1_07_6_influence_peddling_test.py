import pytest
from rorapp.actions.play_influence_peddling import PlayInfluencePeddlingAction
from rorapp.classes.random_resolver import FakeRandomResolver
from rorapp.engine import GameEngine
from rorapp.game_state.game_state_snapshot import GameStateSnapshot
from rorapp.models import Faction, Game


@pytest.mark.django_db
def test_influence_peddling_transfers_card_from_target(
    forum_game: Game, resolver: FakeRandomResolver
):
    # Arrange
    game = forum_game
    faction: Faction = game.factions.get(position=1)
    faction.cards = ["influence peddling"]
    faction.save()

    target: Faction = game.factions.get(position=2)
    target.cards = ["tribune"]
    target.save()

    # Act
    result = GameEngine.submit_action(
        game.id,
        faction.id,
        "Play influence peddling",
        {"Target": f"faction:{target.id}"},
        resolver,
    )

    # Assert
    assert result.success
    faction.refresh_from_db()
    target.refresh_from_db()
    assert "influence peddling" not in faction.cards
    assert "tribune" in faction.cards
    assert "tribune" not in target.cards


@pytest.mark.django_db
def test_influence_peddling_not_allowed_during_revolution_phase(basic_game: Game):
    # Arrange
    game = basic_game
    game.phase = Game.Phase.REVOLUTION
    game.sub_phase = Game.SubPhase.CARD_TRADING
    game.save()

    faction: Faction = game.factions.get(position=1)
    faction.cards = ["influence peddling"]
    faction.save()

    target: Faction = game.factions.get(position=2)
    target.cards = ["tribune"]
    target.save()

    # Act / Assert
    game_state = GameStateSnapshot(game.id)
    assert PlayInfluencePeddlingAction.is_allowed(game_state, faction.id) is None


@pytest.mark.django_db
def test_influence_peddling_allowed_during_senate_phase(basic_game: Game):
    # Arrange
    game = basic_game
    game.phase = Game.Phase.SENATE
    game.sub_phase = Game.SubPhase.OTHER_BUSINESS
    game.save()

    faction: Faction = game.factions.get(position=1)
    faction.cards = ["influence peddling"]
    faction.save()

    target: Faction = game.factions.get(position=2)
    target.cards = ["tribune"]
    target.save()

    # Act / Assert
    game_state = GameStateSnapshot(game.id)
    assert PlayInfluencePeddlingAction.is_allowed(game_state, faction.id) is not None
