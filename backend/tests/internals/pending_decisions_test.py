import pytest
from django.utils.timezone import now

from rorapp.actions.meta.action_manager import manage_actions
from rorapp.classes.faction_status_item import FactionStatusItem
from rorapp.classes.pending_decision_description import PendingDecisionDescription
from rorapp.models import Game, Senator
from rorapp.models.pending_decision import PendingDecision


@pytest.mark.django_db
def test_one_pending_decision_per_faction(basic_game: Game):
    # Arrange
    game = basic_game
    game.phase = Game.Phase.INITIAL
    game.sub_phase = Game.SubPhase.PLAY_STATESMEN_CONCESSIONS
    game.save()

    factions = list(game.factions.order_by("position"))
    for faction in factions:
        faction.add_status_item(FactionStatusItem.AWAITING_DECISION)
        faction.save()

    # Act
    manage_actions(game.id)

    # Assert
    pending = PendingDecision.objects.filter(game=game)
    assert pending.count() == len(factions)
    for faction in factions:
        faction_pending = pending.filter(faction=faction)
        assert faction_pending.count() == 1
        assert (
            faction_pending.first().description
            == PendingDecisionDescription.PLAY_STATESMEN_AND_CONCESSIONS
        )


@pytest.mark.django_db
def test_lowest_position_wins(basic_game: Game):
    # Arrange
    game = basic_game
    game.phase = Game.Phase.FORUM
    game.sub_phase = Game.SubPhase.FACTION_LEADER
    game.save()

    faction = game.factions.first()
    assert faction is not None
    faction.add_status_item(FactionStatusItem.CURRENT_INITIATIVE)
    faction.save()

    leader = Senator.objects.filter(game=game, faction=faction).first()
    assert leader is not None
    leader.add_title(Senator.Title.FACTION_LEADER)
    leader.save()

    # Act
    manage_actions(game.id)

    # Assert — both "Change faction leader" (POSITION=0) and
    # "Keep faction leader" (POSITION=1) are available, but only one
    # pending decision should exist for the faction
    pending = PendingDecision.objects.filter(game=game, faction=faction)
    assert pending.count() == 1
    assert pending.first().description == PendingDecisionDescription.CHOOSE_FACTION_LEADER


@pytest.mark.django_db
def test_no_pending_decisions_when_game_is_finished(basic_game: Game):
    # Arrange
    game = basic_game
    game.phase = Game.Phase.INITIAL
    game.sub_phase = Game.SubPhase.PLAY_STATESMEN_CONCESSIONS
    game.finished_on = now()
    game.save()

    faction = game.factions.first()
    assert faction is not None
    faction.add_status_item(FactionStatusItem.AWAITING_DECISION)
    faction.save()

    # Act
    manage_actions(game.id)

    # Assert
    assert PendingDecision.objects.filter(game=game).count() == 0
