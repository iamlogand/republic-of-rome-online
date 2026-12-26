import pytest

from rorapp.actions.done import DoneAction
from rorapp.engine import GameEngine
from rorapp.actions.ready_card_trading import ReadyCardTradingAction
from rorapp.actions.ready_not_card_trading import ReadyNotCardTradingAction
from rorapp.actions.ready_not_redistribution import ReadyNotRedistributionAction
from rorapp.actions.ready_redistribution import ReadyRedistributionAction
from rorapp.classes.faction_status_item import FactionStatusItem
from rorapp.classes.random_resolver import FakeRandomResolver
from rorapp.models import AvailableAction, Game

READINESS_PHASES = [
    (
        Game.Phase.REVENUE,
        Game.SubPhase.REDISTRIBUTION,
        ReadyRedistributionAction,
        ReadyNotRedistributionAction,
    ),
    (
        Game.Phase.REVOLUTION,
        Game.SubPhase.CARD_TRADING,
        ReadyCardTradingAction,
        ReadyNotCardTradingAction,
    ),
]


def _action_names(game: Game, faction_id: int) -> set[str]:
    return set(
        AvailableAction.objects.filter(game=game, faction_id=faction_id).values_list(
            "base_name", flat=True
        )
    )


@pytest.mark.django_db
@pytest.mark.parametrize(
    ("phase", "sub_phase", "ready_action_class", "ready_not_action_class"),
    READINESS_PHASES,
)
def test_ready_actions_are_used_for_simultaneous_phases(
    basic_game: Game,
    phase: str,
    sub_phase: str,
    ready_action_class,
    ready_not_action_class,
):
    # Arrange
    game = basic_game
    game.phase = phase
    game.sub_phase = sub_phase
    game.save()
    faction = game.factions.first()
    assert faction is not None

    # Act
    GameEngine.recompute_state(game.id)

    # Assert
    action_names = _action_names(game, faction.id)
    assert ready_action_class.NAME in action_names
    assert ready_not_action_class.NAME not in action_names
    assert DoneAction.NAME not in action_names

    ready_action = AvailableAction.objects.get(
        game=game, faction=faction, base_name=ready_action_class.NAME
    )
    assert ready_action.variant_name is None
    assert ready_action.name == "Ready"

    # Act
    result = GameEngine.execute_action(game.id, faction.id, ready_action_class.NAME, {}, FakeRandomResolver())
    GameEngine.recompute_state(game.id)

    # Assert
    assert result.success
    faction.refresh_from_db()
    assert faction.has_status_item(FactionStatusItem.DONE)

    action_names = _action_names(game, faction.id)
    assert ready_action_class.NAME not in action_names
    assert ready_not_action_class.NAME in action_names
    assert DoneAction.NAME not in action_names

    not_ready_action = AvailableAction.objects.get(
        game=game, faction=faction, base_name=ready_not_action_class.NAME
    )
    assert not_ready_action.variant_name is None
    assert not_ready_action.name == "Not ready"

    # Act
    result = GameEngine.execute_action(
        game.id, faction.id, ready_not_action_class.NAME, {}, FakeRandomResolver()
    )

    # Assert
    assert result.success
    faction.refresh_from_db()
    assert not faction.has_status_item(FactionStatusItem.DONE)


@pytest.mark.django_db
@pytest.mark.parametrize("phase", [Game.Phase.INITIAL, Game.Phase.REVOLUTION])
def test_done_action_is_reserved_for_sequential_play_cards(
    basic_game: Game, phase: str
):
    # Arrange
    game = basic_game
    game.phase = phase
    game.sub_phase = Game.SubPhase.PLAY_STATESMEN_CONCESSIONS
    game.save()
    faction = game.factions.first()
    assert faction is not None
    faction.add_status_item(FactionStatusItem.AWAITING_DECISION)
    faction.save()

    # Act
    GameEngine.recompute_state(game.id)

    # Assert
    action_names = _action_names(game, faction.id)
    assert DoneAction.NAME in action_names
    assert ReadyRedistributionAction.NAME not in action_names
    assert ReadyNotRedistributionAction.NAME not in action_names

    done_action = AvailableAction.objects.get(
        game=game, faction=faction, base_name=DoneAction.NAME
    )
    assert done_action.variant_name is None
    assert done_action.name == "Done"
