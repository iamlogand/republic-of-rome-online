import pytest
from django.utils.timezone import now

from rorapp.delivery.get_game_state import get_public_game_state
from rorapp.engine import recompute_state
from rorapp.classes.faction_status_item import FactionStatusItem
from rorapp.classes.pending_decision_description import PendingDecisionDescription
from rorapp.models import Game, Senator
from rorapp.models.pending_decision import PendingDecision


@pytest.mark.django_db
@pytest.mark.parametrize("third_has_chosen", [False, True])
def test_consular_office_lists_all_factions_still_choosing(
    basic_game: Game, third_has_chosen: bool
):
    # Arrange
    game = basic_game
    game.phase = Game.Phase.SENATE
    game.sub_phase = Game.SubPhase.CONSULAR_ELECTION
    game.save()

    first, _, third = game.factions.order_by("position")
    first_consul = Senator.objects.filter(game=game, faction=first).first()
    third_consul = Senator.objects.filter(game=game, faction=third).first()
    assert first_consul is not None and third_consul is not None
    if third_has_chosen:
        third_consul.add_status_item(Senator.StatusItem.PREFERS_ROME_CONSUL)
    for senator in (first_consul, third_consul):
        senator.add_status_item(Senator.StatusItem.INCOMING_CONSUL)
        senator.save()

    # Act
    recompute_state(game.id)

    # Assert
    state, _ = get_public_game_state(game.id)
    expected_factions = [first] if third_has_chosen else [first, third]
    assert state["pending_decisions"] == [
        {
            "faction": faction.id,
            "description": PendingDecisionDescription.SELECT_CONSULAR_OFFICE,
        }
        for faction in expected_factions
    ]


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
    recompute_state(game.id)

    # Assert
    pending = PendingDecision.objects.filter(game=game)
    assert pending.count() == len(factions)
    for faction in factions:
        decision = pending.get(faction=faction)
        assert (
            decision.description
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
    recompute_state(game.id)

    # Assert
    # "Keep faction leader" (POSITION=1) are available, but only one
    # pending decision should exist for the faction
    decision = PendingDecision.objects.get(game=game, faction=faction)
    assert decision.description == PendingDecisionDescription.CHOOSE_FACTION_LEADER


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
    recompute_state(game.id)

    # Assert
    assert PendingDecision.objects.filter(game=game).count() == 0
