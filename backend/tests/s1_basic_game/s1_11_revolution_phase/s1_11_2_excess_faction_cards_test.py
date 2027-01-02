import pytest
from rorapp.actions.discard_faction_cards import DiscardFactionCardsAction
from rorapp.classes.pending_decision_description import PendingDecisionDescription
from rorapp.classes.random_resolver import FakeRandomResolver
from rorapp.engine import execute_action, submit_action, tick
from rorapp.models import (
    AvailableAction,
    Campaign,
    Faction,
    Game,
    Log,
    PendingDecision,
)

HAND = [
    "tribune",
    "concession:mining",
    "blackmail",
    "tribune",
    "statesman:1a",
    "assassin",
    "seduction",
]


def _set_hand(game: Game, position: int, cards: list[str]) -> Faction:
    faction = game.factions.get(position=position)
    faction.cards = cards
    faction.save()
    return faction


def _discarding_faction_ids(game: Game) -> set[int]:
    return set(
        AvailableAction.objects.filter(
            game=game, base_name=DiscardFactionCardsAction.NAME
        ).values_list("faction_id", flat=True)
    )


@pytest.mark.django_db
def test_only_factions_with_more_than_five_cards_must_discard(
    declaration_game: Game, resolver: FakeRandomResolver
):
    # Arrange
    game = declaration_game
    first = _set_hand(game, 1, HAND)
    _set_hand(game, 2, HAND[:5])
    third = _set_hand(game, 3, HAND[:6])

    # Act
    tick(game.id, resolver)

    # Assert
    game.refresh_from_db()
    assert game.sub_phase == Game.SubPhase.FACTION_CARD_DISCARD
    assert _discarding_faction_ids(game) == {first.id, third.id}
    assert set(
        PendingDecision.objects.filter(game=game).values_list(
            "faction_id", "description"
        )
    ) == {
        (first.id, PendingDecisionDescription.DISCARD_FACTION_CARDS),
        (third.id, PendingDecisionDescription.DISCARD_FACTION_CARDS),
    }


@pytest.mark.django_db
def test_revolts_are_declared_once_every_faction_has_discarded(
    land_victor: Campaign, civil_war_flag: None, resolver: FakeRandomResolver
):
    # Arrange
    game = land_victor.game
    first = _set_hand(game, 1, HAND)
    second = _set_hand(game, 2, HAND)
    tick(game.id, resolver)
    selection = {DiscardFactionCardsAction.CARDS_FIELD: [0, 1]}

    # Act
    submit_action(
        game.id, second.id, DiscardFactionCardsAction.NAME, selection, resolver
    )
    game.refresh_from_db()
    sub_phase_after_one = game.sub_phase
    submit_action(
        game.id, first.id, DiscardFactionCardsAction.NAME, selection, resolver
    )

    # Assert
    game.refresh_from_db()
    assert sub_phase_after_one == Game.SubPhase.FACTION_CARD_DISCARD
    assert game.sub_phase == Game.SubPhase.REVOLT_DECLARATION


@pytest.mark.django_db
def test_discard_step_passes_when_no_faction_has_excess_cards(
    land_victor: Campaign, civil_war_flag: None, resolver: FakeRandomResolver
):
    # Arrange
    game = land_victor.game
    _set_hand(game, 1, HAND[:5])

    # Act
    tick(game.id, resolver)

    # Assert
    game.refresh_from_db()
    assert game.sub_phase == Game.SubPhase.REVOLT_DECLARATION


@pytest.mark.django_db
def test_only_the_selected_copy_of_a_card_is_discarded(
    declaration_game: Game, resolver: FakeRandomResolver
):
    # Arrange
    game = declaration_game
    faction = _set_hand(game, 1, HAND)
    tick(game.id, resolver)

    # Act
    result = execute_action(
        game.id,
        faction.id,
        DiscardFactionCardsAction.NAME,
        {DiscardFactionCardsAction.CARDS_FIELD: [3, "4"]},
        resolver,
    )

    # Assert
    assert result.success
    faction.refresh_from_db()
    assert faction.cards == [
        "tribune",
        "concession:mining",
        "blackmail",
        "assassin",
        "seduction",
    ]


@pytest.mark.django_db
@pytest.mark.parametrize(
    "discarded, expected",
    [
        (["tribune"], "a tribune"),
        (["tribune", "tribune"], "2 tribunes"),
        (["assassin"], "an assassin"),
        (["concession:harbor fees"], "the harbor fees concession"),
        (
            ["blackmail", "statesman:1a"],
            "a blackmail card and P. Cornelius Scipio Africanus",
        ),
        (
            ["influence peddling", "seduction", "seduction"],
            "an influence peddling card and 2 seduction cards",
        ),
    ],
)
def test_discarded_cards_are_named_in_the_log(
    declaration_game: Game,
    resolver: FakeRandomResolver,
    discarded: list[str],
    expected: str,
):
    # Arrange
    game = declaration_game
    faction = _set_hand(game, 1, discarded + HAND[:5])
    tick(game.id, resolver)

    # Act
    execute_action(
        game.id,
        faction.id,
        DiscardFactionCardsAction.NAME,
        {DiscardFactionCardsAction.CARDS_FIELD: list(range(len(discarded)))},
        resolver,
    )

    # Assert
    assert Log.objects.filter(
        game=game, text=f"Faction 1 discarded {expected}."
    ).exists()


@pytest.mark.django_db
@pytest.mark.parametrize(
    "selected", [None, [], [0], [0, 1, 2], [0, 0], [0, "0"], [0, 7], [0, -1], [0, True]]
)
def test_discard_requires_exactly_the_excess_cards(
    declaration_game: Game, resolver: FakeRandomResolver, selected: object
):
    # Arrange
    game = declaration_game
    faction = _set_hand(game, 1, HAND)
    tick(game.id, resolver)

    # Act
    result = submit_action(
        game.id,
        faction.id,
        DiscardFactionCardsAction.NAME,
        {DiscardFactionCardsAction.CARDS_FIELD: selected},
        resolver,
    )

    # Assert
    assert not result.success
    faction.refresh_from_db()
    assert faction.cards == HAND
