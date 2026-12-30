import pytest
from rorapp.actions.attempt_persuasion import AttemptPersuasionAction
from rorapp.actions.counter_bribe import CounterBribeAction
from rorapp.actions.continue_persuasion import ContinuePersuasionAction
from rorapp.actions.skip_counter_bribe import SkipCounterBribeAction
from rorapp.actions.skip_persuasion_attempt import SkipPersuasionAttemptAction
from rorapp.classes.faction_status_item import FactionStatusItem
from rorapp.classes.pending_decision_description import PendingDecisionDescription
from rorapp.classes.random_resolver import FakeRandomResolver
from rorapp.engine import execute_action, submit_action, tick
from rorapp.game_state.game_state_snapshot import GameStateSnapshot
from rorapp.effects.persuasion_counter_bribe_first import (
    PersuasionCounterBribeFirstEffect,
)
from rorapp.classes.game_effect_item import GameEffect
from rorapp.models import (
    AvailableAction,
    Faction,
    Game,
    Log,
    PendingDecision,
    Senator,
)


# NOTE on execute_action: Many persuasion tests deliberately check intermediate
# state between execute and tick (e.g. sub_phase right after execute, senator
# status items before tick, bribe transfer before tick, counter-briber rotation
# between individual skip actions). These use execute_action() /
# direct Effect.execute() calls to avoid submit_action's auto-tick disrupting
# the intermediate assertions.


def _setup_persuasion_attempt(game: Game) -> tuple[Faction, Senator, Senator]:
    game.sub_phase = Game.SubPhase.PERSUASION_ATTEMPT
    game.save()

    faction1: Faction = game.factions.get(position=1)
    faction1.add_status_item(FactionStatusItem.CURRENT_INITIATIVE)
    faction1.save()

    persuader = faction1.senators.filter(alive=True).first()
    assert persuader is not None
    persuader.oratory = 4
    persuader.influence = 2
    persuader.talents = 5
    persuader.location = "Rome"
    persuader.save()

    target = Senator.objects.create(
        game=game,
        faction=None,
        family_name="Testius",
        code="99",
        military=0,
        oratory=1,
        loyalty=4,
        influence=1,
        talents=0,
        location="Rome",
    )

    return faction1, persuader, target


def _reach_persuasion_decision(
    game: Game,
    faction1: Faction,
    persuader: Senator,
    target: Senator,
    resolver: FakeRandomResolver,
) -> None:
    submit_action(
        game.id,
        faction1.id,
        "Attempt persuasion",
        {
            "Persuader": str(persuader.id),
            "Target": str(target.id),
            "Talents": "0",
        },
        resolver,
    )
    faction2: Faction = game.factions.get(position=2)
    submit_action(game.id, faction2.id, "Skip", {}, resolver)
    faction3: Faction = game.factions.get(position=3)
    submit_action(game.id, faction3.id, "Skip", {}, resolver)


@pytest.mark.django_db
def test_attempt_persuasion_transitions_to_counter_bribe(
    forum_game: Game, resolver: FakeRandomResolver
):
    # Arrange
    game = forum_game
    faction1, persuader, target = _setup_persuasion_attempt(game)

    # Act
    result = execute_action(
        game.id,
        faction1.id,
        "Attempt persuasion",
        {
            "Persuader": str(persuader.id),
            "Target": str(target.id),
            "Talents": "0",
        },
        resolver,
    )

    # Assert
    assert result.success
    game.refresh_from_db()
    assert game.sub_phase == Game.SubPhase.PERSUASION_COUNTER_BRIBE


@pytest.mark.django_db
def test_attempt_persuasion_sets_senator_status_items(
    forum_game: Game, resolver: FakeRandomResolver
):
    # Arrange
    game = forum_game
    faction1, persuader, target = _setup_persuasion_attempt(game)

    # Act
    execute_action(
        game.id,
        faction1.id,
        "Attempt persuasion",
        {
            "Persuader": str(persuader.id),
            "Target": str(target.id),
            "Talents": "0",
        },
        resolver,
    )

    # Assert
    persuader.refresh_from_db()
    target.refresh_from_db()
    assert persuader.has_status_item(Senator.StatusItem.PERSUADER)
    assert target.has_status_item(Senator.StatusItem.PERSUASION_TARGET)


@pytest.mark.django_db
def test_attempt_persuasion_transfers_bribe_immediately(
    forum_game: Game, resolver: FakeRandomResolver
):
    # Arrange
    game = forum_game
    faction1, persuader, target = _setup_persuasion_attempt(game)

    # Act
    execute_action(
        game.id,
        faction1.id,
        "Attempt persuasion",
        {
            "Persuader": str(persuader.id),
            "Target": str(target.id),
            "Talents": "3",
        },
        resolver,
    )

    # Assert
    persuader.refresh_from_db()
    target.refresh_from_db()
    assert persuader.talents == 2
    assert target.talents == 3


@pytest.mark.django_db
def test_first_counter_briber_assigned_clockwise_from_persuader(
    forum_game: Game, resolver: FakeRandomResolver
):
    # Arrange
    game = forum_game
    faction1, persuader, target = _setup_persuasion_attempt(game)
    faction2: Faction = game.factions.get(position=2)
    faction2.treasury = 5
    faction2.save()

    execute_action(
        game.id,
        faction1.id,
        "Attempt persuasion",
        {
            "Persuader": str(persuader.id),
            "Target": str(target.id),
            "Talents": "0",
        },
        resolver,
    )

    # Act
    PersuasionCounterBribeFirstEffect.execute(game.id, GameStateSnapshot(game.id), resolver)

    # Assert
    faction2.refresh_from_db()
    assert faction2.has_status_item(FactionStatusItem.CURRENT_COUNTER_BRIBER)


@pytest.mark.django_db
def test_counter_bribe_rotation_advances_clockwise(
    forum_game: Game, resolver: FakeRandomResolver
):
    # Arrange
    game = forum_game
    faction1, persuader, target = _setup_persuasion_attempt(game)
    execute_action(
        game.id,
        faction1.id,
        "Attempt persuasion",
        {
            "Persuader": str(persuader.id),
            "Target": str(target.id),
            "Talents": "0",
        },
        resolver,
    )
    tick(game.id)
    faction2: Faction = game.factions.get(position=2)

    # Act
    execute_action(game.id, faction2.id, "Skip", {}, resolver)
    tick(game.id)

    # Assert
    faction3: Faction = game.factions.get(position=3)
    faction3.refresh_from_db()
    assert faction3.has_status_item(FactionStatusItem.CURRENT_COUNTER_BRIBER)


@pytest.mark.django_db
def test_counter_bribe_rotation_wraps_around_skipping_persuader(
    forum_game: Game, resolver: FakeRandomResolver
):
    # Arrange
    game = forum_game
    game.sub_phase = Game.SubPhase.PERSUASION_ATTEMPT
    game.save()
    faction2: Faction = game.factions.get(position=2)
    faction2.add_status_item(FactionStatusItem.CURRENT_INITIATIVE)
    faction2.save()

    persuader = faction2.senators.filter(alive=True).first()
    assert persuader is not None
    persuader.oratory = 4
    persuader.influence = 2
    persuader.talents = 5
    persuader.location = "Rome"
    persuader.save()

    target = Senator.objects.create(
        game=game,
        faction=None,
        family_name="Testius",
        code="99",
        military=0,
        oratory=1,
        loyalty=4,
        influence=1,
        talents=0,
        location="Rome",
    )

    execute_action(
        game.id,
        faction2.id,
        "Attempt persuasion",
        {"Persuader": str(persuader.id), "Target": str(target.id), "Talents": "0"},
        resolver,
    )
    tick(game.id)
    faction3: Faction = game.factions.get(position=3)

    # Act
    execute_action(game.id, faction3.id, "Skip", {}, resolver)
    tick(game.id)

    # Assert
    faction1: Faction = game.factions.get(position=1)
    faction1.refresh_from_db()
    assert faction1.has_status_item(FactionStatusItem.CURRENT_COUNTER_BRIBER)


@pytest.mark.django_db
def test_all_skip_counter_bribe_transitions_to_persuasion_decision(
    forum_game: Game, resolver: FakeRandomResolver
):
    # Arrange
    game = forum_game
    faction1, persuader, target = _setup_persuasion_attempt(game)
    submit_action(
        game.id,
        faction1.id,
        "Attempt persuasion",
        {
            "Persuader": str(persuader.id),
            "Target": str(target.id),
            "Talents": "0",
        },
        resolver,
    )
    faction2: Faction = game.factions.get(position=2)
    submit_action(game.id, faction2.id, "Skip", {}, resolver)

    # Act
    faction3: Faction = game.factions.get(position=3)
    resolver.dice_rolls = [5, 5]
    submit_action(game.id, faction3.id, "Skip", {}, resolver)

    # Assert
    game.refresh_from_db()
    assert game.sub_phase == Game.SubPhase.ATTRACT_KNIGHT
    assert not any(
        f.has_status_item(FactionStatusItem.COUNTER_BRIBED) for f in game.factions.all()
    )


@pytest.mark.django_db
def test_counter_bribe_transfers_money_immediately(
    forum_game: Game, resolver: FakeRandomResolver
):
    # Arrange
    game = forum_game
    faction1, persuader, target = _setup_persuasion_attempt(game)
    execute_action(
        game.id,
        faction1.id,
        "Attempt persuasion",
        {
            "Persuader": str(persuader.id),
            "Target": str(target.id),
            "Talents": "0",
        },
        resolver,
    )
    tick(game.id)

    faction2: Faction = game.factions.get(position=2)
    faction2.treasury = 5
    faction2.save()

    # Act
    result = execute_action(
        game.id, faction2.id, "Counter-bribe", {"Talents": "3"}, resolver
    )

    # Assert
    assert result.success
    faction2.refresh_from_db()
    assert faction2.treasury == 2
    target.refresh_from_db()
    assert target.talents == 3


@pytest.mark.django_db
def test_additional_bribe_rejected_when_no_counter_bribe_made(
    forum_game: Game, resolver: FakeRandomResolver
):
    # Arrange
    game = forum_game
    faction1, persuader, target = _setup_persuasion_attempt(game)
    resolver.dice_rolls = [5, 5]
    _reach_persuasion_decision(game, faction1, persuader, target, resolver)

    # Act
    result = execute_action(
        game.id, faction1.id, "Continue persuasion", {"Talents": "1"}, resolver
    )

    # Assert
    assert not result.success


@pytest.mark.django_db
def test_persuasion_succeeds(forum_game: Game, resolver: FakeRandomResolver):
    # Arrange
    game = forum_game
    faction1, persuader, target = _setup_persuasion_attempt(game)
    resolver.dice_rolls = [1, 0]

    # Act
    _reach_persuasion_decision(game, faction1, persuader, target, resolver)

    # Assert
    target.refresh_from_db()
    assert target.faction_id == faction1.id
    game.refresh_from_db()
    assert game.sub_phase == Game.SubPhase.ATTRACT_KNIGHT


@pytest.mark.django_db
def test_persuasion_fails(forum_game: Game, resolver: FakeRandomResolver):
    # Arrange
    game = forum_game
    faction1, persuader, target = _setup_persuasion_attempt(game)
    resolver.dice_rolls = [5]

    # Act
    _reach_persuasion_decision(game, faction1, persuader, target, resolver)

    # Assert
    target.refresh_from_db()
    assert target.faction_id is None
    game.refresh_from_db()
    assert game.sub_phase == Game.SubPhase.ATTRACT_KNIGHT


@pytest.mark.django_db
def test_persuasion_clears_persuader_status_items(
    forum_game: Game, resolver: FakeRandomResolver
):
    # Arrange
    game = forum_game
    faction1, persuader, target = _setup_persuasion_attempt(game)
    resolver.dice_rolls = [5, 5]

    # Act
    _reach_persuasion_decision(game, faction1, persuader, target, resolver)

    # Assert
    persuader.refresh_from_db()
    assert not persuader.has_status_item(Senator.StatusItem.PERSUADER)
    assert persuader.get_bribe_amount() is None


@pytest.mark.django_db
def test_persuasion_clears_target_status_item(
    forum_game: Game, resolver: FakeRandomResolver
):
    # Arrange
    game = forum_game
    faction1, persuader, target = _setup_persuasion_attempt(game)
    resolver.dice_rolls = [5, 5]

    # Act
    _reach_persuasion_decision(game, faction1, persuader, target, resolver)

    # Assert
    target.refresh_from_db()
    assert not target.has_status_item(Senator.StatusItem.PERSUASION_TARGET)


@pytest.mark.django_db
def test_aligned_target_applies_seven_penalty_to_roll(
    forum_game: Game, resolver: FakeRandomResolver
):
    # Arrange
    game = forum_game
    game.sub_phase = Game.SubPhase.PERSUASION_ATTEMPT
    game.save()
    faction1: Faction = game.factions.get(position=1)
    faction1.add_status_item(FactionStatusItem.CURRENT_INITIATIVE)
    faction1.save()

    persuader = faction1.senators.filter(alive=True).first()
    assert persuader is not None
    persuader.oratory = 7
    persuader.influence = 5
    persuader.talents = 0
    persuader.location = "Rome"
    persuader.save()

    faction2: Faction = game.factions.get(position=2)
    aligned_target = faction2.senators.filter(alive=True).first()
    assert aligned_target is not None
    aligned_target.loyalty = 3
    aligned_target.talents = 0
    aligned_target.location = "Rome"
    aligned_target.save()

    submit_action(
        game.id,
        faction1.id,
        "Attempt persuasion",
        {
            "Persuader": str(persuader.id),
            "Target": str(aligned_target.id),
            "Talents": "0",
        },
        resolver,
    )
    faction2_obj: Faction = game.factions.get(position=2)
    submit_action(game.id, faction2_obj.id, "Skip", {}, resolver)
    faction3: Faction = game.factions.get(position=3)
    resolver.dice_rolls = [3]

    # Act
    submit_action(game.id, faction3.id, "Skip", {}, resolver)

    # Assert
    aligned_target.refresh_from_db()
    assert aligned_target.faction_id == faction2.id


@pytest.mark.django_db
def test_roll_equal_to_threshold_fails(forum_game: Game, resolver: FakeRandomResolver):
    # Arrange
    game = forum_game
    faction1, persuader, target = _setup_persuasion_attempt(game)
    persuader.oratory = 5
    persuader.influence = 5
    persuader.save()
    target.loyalty = 0
    target.save()
    resolver.dice_rolls = [10]

    # Act
    _reach_persuasion_decision(game, faction1, persuader, target, resolver)

    # Assert
    target.refresh_from_db()
    assert target.faction_id is None


@pytest.mark.django_db
def test_era_ends_roll_at_threshold_fails(
    forum_game: Game, resolver: FakeRandomResolver
):
    # Arrange
    game = forum_game
    game.era_ends = True
    game.save()
    faction1, persuader, target = _setup_persuasion_attempt(game)
    persuader.oratory = 5
    persuader.influence = 5
    persuader.save()
    target.loyalty = 0
    target.save()
    resolver.dice_rolls = [9]

    # Act
    _reach_persuasion_decision(game, faction1, persuader, target, resolver)

    # Assert
    target.refresh_from_db()
    assert target.faction_id is None


@pytest.mark.django_db
def test_era_ends_roll_below_threshold_succeeds(
    forum_game: Game, resolver: FakeRandomResolver
):
    # Arrange
    game = forum_game
    game.era_ends = True
    game.save()
    faction1, persuader, target = _setup_persuasion_attempt(game)
    persuader.oratory = 5
    persuader.influence = 5
    persuader.save()
    target.loyalty = 0
    target.save()
    resolver.dice_rolls = [3, 5]

    # Act
    _reach_persuasion_decision(game, faction1, persuader, target, resolver)

    # Assert
    target.refresh_from_db()
    assert target.faction_id == faction1.id


@pytest.mark.django_db
def test_seduction_resolves_immediately(forum_game: Game, resolver: FakeRandomResolver):
    # Arrange
    game = forum_game
    faction1, persuader, target = _setup_persuasion_attempt(game)
    faction1.add_card("seduction")
    faction1.save()
    resolver.dice_rolls = [1, 0]

    # Act
    result = submit_action(
        game.id,
        faction1.id,
        "Attempt persuasion",
        {
            "Persuader": str(persuader.id),
            "Target": str(target.id),
            "Talents": "0",
            "Seduction": True,
        },
        resolver,
    )

    # Assert
    assert result.success
    game.refresh_from_db()
    assert game.sub_phase == Game.SubPhase.ATTRACT_KNIGHT


@pytest.mark.django_db
def test_seduction_consumes_card(forum_game: Game, resolver: FakeRandomResolver):
    # Arrange
    game = forum_game
    faction1, persuader, target = _setup_persuasion_attempt(game)
    faction1.add_card("seduction")
    faction1.save()
    resolver.dice_rolls = [1, 0]

    # Act
    submit_action(
        game.id,
        faction1.id,
        "Attempt persuasion",
        {
            "Persuader": str(persuader.id),
            "Target": str(target.id),
            "Talents": "0",
            "Seduction": True,
        },
        resolver,
    )

    # Assert
    faction1.refresh_from_db()
    assert not faction1.has_card("seduction")


@pytest.mark.django_db
def test_blackmail_resolves_immediately(forum_game: Game, resolver: FakeRandomResolver):
    # Arrange
    game = forum_game
    faction1, persuader, target = _setup_persuasion_attempt(game)
    faction1.add_card("blackmail")
    faction1.save()
    resolver.dice_rolls = [1, 0]

    # Act
    result = submit_action(
        game.id,
        faction1.id,
        "Attempt persuasion",
        {
            "Persuader": str(persuader.id),
            "Target": str(target.id),
            "Talents": "0",
            "Blackmail": True,
        },
        resolver,
    )

    # Assert
    assert result.success
    game.refresh_from_db()
    assert game.sub_phase == Game.SubPhase.ATTRACT_KNIGHT


@pytest.mark.django_db
def test_blackmail_consumes_card(forum_game: Game, resolver: FakeRandomResolver):
    # Arrange
    game = forum_game
    faction1, persuader, target = _setup_persuasion_attempt(game)
    faction1.add_card("blackmail")
    faction1.save()
    resolver.dice_rolls = [1, 0]

    # Act
    submit_action(
        game.id,
        faction1.id,
        "Attempt persuasion",
        {
            "Persuader": str(persuader.id),
            "Target": str(target.id),
            "Talents": "0",
            "Blackmail": True,
        },
        resolver,
    )

    # Assert
    faction1.refresh_from_db()
    assert not faction1.has_card("blackmail")


@pytest.mark.django_db
def test_blackmail_applies_penalty_on_failure(
    forum_game: Game, resolver: FakeRandomResolver
):
    # Arrange
    game = forum_game
    faction1, persuader, target = _setup_persuasion_attempt(game)
    faction1.add_card("blackmail")
    faction1.save()
    target.influence = 5
    target.popularity = 4
    target.save()
    resolver.dice_rolls = [5, 5, 3, 2, 2, 1]

    # Act
    submit_action(
        game.id,
        faction1.id,
        "Attempt persuasion",
        {
            "Persuader": str(persuader.id),
            "Target": str(target.id),
            "Talents": "0",
            "Blackmail": True,
        },
        resolver,
    )

    # Assert
    target.refresh_from_db()
    assert target.faction_id is None
    assert target.influence == 0
    assert target.popularity == 1


@pytest.mark.django_db
def test_blackmail_no_penalty_on_success(
    forum_game: Game, resolver: FakeRandomResolver
):
    # Arrange
    game = forum_game
    faction1, persuader, target = _setup_persuasion_attempt(game)
    faction1.add_card("blackmail")
    faction1.save()
    target.influence = 5
    target.popularity = 4
    target.save()
    resolver.dice_rolls = [1, 0]

    # Act
    submit_action(
        game.id,
        faction1.id,
        "Attempt persuasion",
        {
            "Persuader": str(persuader.id),
            "Target": str(target.id),
            "Talents": "0",
            "Blackmail": True,
        },
        resolver,
    )

    # Assert
    target.refresh_from_db()
    assert target.faction_id == faction1.id
    assert target.influence == 5
    assert target.popularity == 4


@pytest.mark.django_db
def test_seduction_rejected_without_card(
    forum_game: Game, resolver: FakeRandomResolver
):
    # Arrange
    game = forum_game
    faction1, persuader, target = _setup_persuasion_attempt(game)

    # Act
    result = execute_action(
        game.id,
        faction1.id,
        "Attempt persuasion",
        {
            "Persuader": str(persuader.id),
            "Target": str(target.id),
            "Talents": "0",
            "Seduction": True,
        },
        resolver,
    )

    # Assert
    assert not result.success


@pytest.mark.django_db
def test_both_cards_rejected(forum_game: Game, resolver: FakeRandomResolver):
    # Arrange
    game = forum_game
    faction1, persuader, target = _setup_persuasion_attempt(game)
    faction1.add_card("seduction")
    faction1.add_card("blackmail")
    faction1.save()

    # Act
    result = execute_action(
        game.id,
        faction1.id,
        "Attempt persuasion",
        {
            "Persuader": str(persuader.id),
            "Target": str(target.id),
            "Talents": "0",
            "Seduction": True,
            "Blackmail": True,
        },
        resolver,
    )

    # Assert
    assert not result.success


@pytest.mark.django_db
def test_additional_bribe_triggers_new_counter_bribe_round(
    forum_game: Game, resolver: FakeRandomResolver
):
    # Arrange
    game = forum_game
    faction1, persuader, target = _setup_persuasion_attempt(game)
    faction2: Faction = game.factions.get(position=2)
    faction2.treasury = 10
    faction2.save()

    submit_action(
        game.id,
        faction1.id,
        "Attempt persuasion",
        {
            "Persuader": str(persuader.id),
            "Target": str(target.id),
            "Talents": "0",
        },
        resolver,
    )
    submit_action(game.id, faction2.id, "Counter-bribe", {"Talents": "2"}, resolver)
    faction3: Faction = game.factions.get(position=3)
    submit_action(game.id, faction3.id, "Skip", {}, resolver)

    result = submit_action(
        game.id, faction1.id, "Continue persuasion", {"Talents": "3"}, resolver
    )
    assert result.success
    faction2.refresh_from_db()
    submit_action(game.id, faction2.id, "Skip", {}, resolver)
    faction3.refresh_from_db()
    submit_action(game.id, faction3.id, "Skip", {}, resolver)
    resolver.dice_rolls = [2]

    # Act
    submit_action(
        game.id, faction1.id, "Continue persuasion", {"Talents": "0"}, resolver
    )

    # Assert
    target.refresh_from_db()
    assert target.faction_id == faction1.id
    game.refresh_from_db()
    assert game.sub_phase == Game.SubPhase.ATTRACT_KNIGHT


def _open_bidding(
    game: Game, initial_bribe: int, resolver: FakeRandomResolver
) -> tuple[Faction, Senator, Senator]:
    faction, persuader, target = _setup_persuasion_attempt(game)
    submit_action(
        game.id,
        faction.id,
        "Attempt persuasion",
        {
            "Persuader": str(persuader.id),
            "Target": str(target.id),
            "Talents": str(initial_bribe),
        },
        resolver,
    )
    return faction, persuader, target


def _everyone_passes(game: Game, resolver: FakeRandomResolver) -> None:
    for position in (2, 3):
        faction = game.factions.get(position=position)
        assert submit_action(game.id, faction.id, "Skip", {}, resolver).success


@pytest.mark.django_db
def test_persuader_who_spent_talents_decides_again_when_everyone_passes(
    forum_game: Game, resolver: FakeRandomResolver
):
    # Arrange
    game = forum_game
    faction, persuader, target = _open_bidding(game, 1, resolver)

    # Act
    _everyone_passes(game, resolver)
    game.refresh_from_db()
    first_decision = game.sub_phase
    result = submit_action(
        game.id, faction.id, "Continue persuasion", {"Talents": "2"}, resolver
    )
    _everyone_passes(game, resolver)

    # Assert
    assert first_decision == Game.SubPhase.PERSUASION_DECISION
    assert result.success
    game.refresh_from_db()
    assert game.sub_phase == Game.SubPhase.PERSUASION_DECISION
    persuader.refresh_from_db()
    target.refresh_from_db()
    assert persuader.talents == 2
    assert target.talents == 3
    assert target.faction_id is None


@pytest.mark.django_db
@pytest.mark.parametrize("initial_bribe", [0, 5])
def test_persuasion_is_rolled_when_persuader_has_nothing_left_to_decide(
    forum_game: Game, resolver: FakeRandomResolver, initial_bribe: int
):
    # Arrange
    game = forum_game
    _, _, target = _open_bidding(game, initial_bribe, resolver)
    resolver.dice_rolls = [12]

    # Act
    _everyone_passes(game, resolver)

    # Assert
    game.refresh_from_db()
    assert game.sub_phase == Game.SubPhase.ATTRACT_KNIGHT
    target.refresh_from_db()
    assert target.faction_id is None


@pytest.mark.django_db
@pytest.mark.parametrize("card", ["Seduction", "Blackmail"])
def test_uncounterable_attempt_with_a_bribe_is_rolled_immediately(
    forum_game: Game, resolver: FakeRandomResolver, card: str
):
    # Arrange
    game = forum_game
    faction, persuader, target = _setup_persuasion_attempt(game)
    faction.add_card(card.lower())
    faction.save()
    resolver.dice_rolls = [2]

    # Act
    result = submit_action(
        game.id,
        faction.id,
        "Attempt persuasion",
        {
            "Persuader": str(persuader.id),
            "Target": str(target.id),
            "Talents": "2",
            card: True,
        },
        resolver,
    )

    # Assert
    assert result.success
    target.refresh_from_db()
    assert target.faction_id == faction.id
    game.refresh_from_db()
    assert game.sub_phase == Game.SubPhase.ATTRACT_KNIGHT


@pytest.mark.django_db
def test_evil_omens_grants_bonus_to_persuasion(
    forum_game: Game, resolver: FakeRandomResolver
):
    # Arrange
    game = forum_game
    game.add_effect(GameEffect.EVIL_OMENS)
    game.save()
    faction1, persuader, target = _setup_persuasion_attempt(game)
    resolver.dice_rolls = [3]

    # Act
    _reach_persuasion_decision(game, faction1, persuader, target, resolver)

    # Assert
    target.refresh_from_db()
    assert target.faction_id == faction1.id


@pytest.mark.django_db
def test_without_evil_omens_same_roll_fails_persuasion(
    forum_game: Game, resolver: FakeRandomResolver
):
    # Arrange
    game = forum_game
    faction1, persuader, target = _setup_persuasion_attempt(game)
    resolver.dice_rolls = [3]

    # Act
    _reach_persuasion_decision(game, faction1, persuader, target, resolver)

    # Assert
    target.refresh_from_db()
    assert target.faction_id is None


@pytest.mark.django_db
def test_evil_omens_counted_in_zero_chance_check(
    forum_game: Game, resolver: FakeRandomResolver
):
    # Arrange
    game = forum_game
    game.add_effect(GameEffect.EVIL_OMENS)
    game.save()
    faction1, persuader, target = _setup_persuasion_attempt(game)
    target.loyalty = 5
    target.save()

    # Act
    result = submit_action(
        game.id,
        faction1.id,
        "Attempt persuasion",
        {
            "Persuader": str(persuader.id),
            "Target": str(target.id),
            "Talents": "0",
        },
        resolver,
    )

    # Assert
    assert result.success
    assert Log.objects.filter(game=game, text__contains="(3% success chance)").exists()


@pytest.mark.django_db
def test_blackmail_penalty_takes_popularity_below_zero(
    forum_game: Game, resolver: FakeRandomResolver
):
    # Arrange
    game = forum_game
    faction1, persuader, target = _setup_persuasion_attempt(game)
    faction1.add_card("blackmail")
    faction1.save()
    target.influence = 5
    target.popularity = 0
    target.save()
    resolver.dice_rolls = [5, 3, 7]

    # Act
    submit_action(
        game.id,
        faction1.id,
        "Attempt persuasion",
        {
            "Persuader": str(persuader.id),
            "Target": str(target.id),
            "Talents": "0",
            "Blackmail": True,
        },
        resolver,
    )

    # Assert
    target.refresh_from_db()
    assert target.influence == 2
    assert target.popularity == -7


@pytest.mark.django_db
def test_blackmail_penalty_stops_at_minus_nine_popularity(
    forum_game: Game, resolver: FakeRandomResolver
):
    # Arrange
    game = forum_game
    faction1, persuader, target = _setup_persuasion_attempt(game)
    faction1.add_card("blackmail")
    faction1.save()
    target.popularity = -5
    target.save()
    resolver.dice_rolls = [5, 3, 7]

    # Act
    submit_action(
        game.id,
        faction1.id,
        "Attempt persuasion",
        {
            "Persuader": str(persuader.id),
            "Target": str(target.id),
            "Talents": "0",
            "Blackmail": True,
        },
        resolver,
    )

    # Assert
    target.refresh_from_db()
    assert target.popularity == -9
    assert Log.objects.filter(
        game=game, text__contains="lost 1 influence and 4 popularity"
    ).exists()


@pytest.mark.django_db
def test_zero_chance_attempt_rejected(forum_game: Game, resolver: FakeRandomResolver):
    # Arrange
    game = forum_game
    faction1, persuader, target = _setup_persuasion_attempt(game)
    persuader.talents = 0
    persuader.save()
    target.loyalty = 9
    target.save()

    # Act
    result = execute_action(
        game.id,
        faction1.id,
        "Attempt persuasion",
        {
            "Persuader": str(persuader.id),
            "Target": str(target.id),
            "Talents": "0",
        },
        resolver,
    )

    # Assert
    assert not result.success


@pytest.mark.django_db
def test_zero_chance_attempt_allowed_with_blackmail(
    forum_game: Game, resolver: FakeRandomResolver
):
    # Arrange
    game = forum_game
    faction1, persuader, target = _setup_persuasion_attempt(game)
    faction1.add_card("blackmail")
    faction1.save()
    persuader.talents = 0
    persuader.save()
    target.loyalty = 9
    target.influence = 5
    target.popularity = 4
    target.save()
    resolver.dice_rolls = [5, 3, 2]

    # Act
    result = submit_action(
        game.id,
        faction1.id,
        "Attempt persuasion",
        {
            "Persuader": str(persuader.id),
            "Target": str(target.id),
            "Talents": "0",
            "Blackmail": True,
        },
        resolver,
    )

    # Assert
    assert result.success
    target.refresh_from_db()
    assert target.faction_id is None
    assert target.influence == 2
    assert target.popularity == 2


def _setup_hopeless_persuasion_attempt(game: Game) -> Faction:
    faction, persuader, target = _setup_persuasion_attempt(game)
    persuader.oratory = 1
    persuader.influence = 1
    persuader.talents = 0
    persuader.save()
    target.loyalty = 6
    target.save()
    return faction


def _offered_actions(game: Game, faction: Faction) -> set[str]:
    return set(
        AvailableAction.objects.filter(game=game, faction=faction).values_list(
            "base_name", flat=True
        )
    )


@pytest.mark.django_db
@pytest.mark.parametrize("cards", [[], ["seduction"]])
def test_only_skipping_is_offered_when_no_attempt_can_succeed(
    forum_game: Game, cards: list[str]
):
    # Arrange
    faction = _setup_hopeless_persuasion_attempt(forum_game)
    faction.cards = cards
    faction.save()

    # Act
    tick(forum_game.id)

    # Assert
    forum_game.refresh_from_db()
    assert forum_game.sub_phase == Game.SubPhase.PERSUASION_ATTEMPT
    offered = _offered_actions(forum_game, faction)
    assert AttemptPersuasionAction.NAME not in offered
    assert SkipPersuasionAttemptAction.NAME in offered


@pytest.mark.django_db
def test_attempt_is_offered_when_it_can_succeed(forum_game: Game):
    # Arrange
    faction, _, _ = _setup_persuasion_attempt(forum_game)

    # Act
    tick(forum_game.id)

    # Assert
    assert AttemptPersuasionAction.NAME in _offered_actions(forum_game, faction)


@pytest.mark.django_db
def test_attempt_is_offered_when_evil_omens_give_a_chance(forum_game: Game):
    # Arrange
    forum_game.add_effect(GameEffect.EVIL_OMENS)
    faction = _setup_hopeless_persuasion_attempt(forum_game)

    # Act
    tick(forum_game.id)

    # Assert
    assert AttemptPersuasionAction.NAME in _offered_actions(forum_game, faction)


@pytest.mark.django_db
def test_hopeless_attempt_is_offered_with_blackmail(forum_game: Game):
    # Arrange
    faction = _setup_hopeless_persuasion_attempt(forum_game)
    faction.add_card("blackmail")
    faction.save()

    # Act
    tick(forum_game.id)

    # Assert
    assert AttemptPersuasionAction.NAME in _offered_actions(forum_game, faction)


@pytest.mark.django_db
@pytest.mark.parametrize("cards", [[], ["blackmail"]])
def test_pending_decision_is_the_same_whatever_cards_the_faction_holds(
    forum_game: Game, cards: list[str]
):
    # Arrange
    faction = _setup_hopeless_persuasion_attempt(forum_game)
    faction.cards = cards
    faction.save()

    # Act
    tick(forum_game.id)

    # Assert
    assert list(
        PendingDecision.objects.filter(game=forum_game).values_list(
            "faction_id", "description"
        )
    ) == [(faction.id, PendingDecisionDescription.ATTEMPT_PERSUASION)]
