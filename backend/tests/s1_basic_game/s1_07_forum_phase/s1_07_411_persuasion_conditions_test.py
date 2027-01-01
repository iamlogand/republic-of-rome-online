import pytest
from rorapp.actions.attempt_persuasion import AttemptPersuasionAction
from rorapp.classes.faction_status_item import FactionStatusItem
from rorapp.classes.random_resolver import FakeRandomResolver
from rorapp.delivery.get_game_state import get_public_game_state
from rorapp.effects.persuasion_auto_skip import PersuasionAutoSkipEffect
from rorapp.models import Faction, Game, Senator
from rorapp.game_state.game_state_snapshot import GameStateSnapshot


def _setup_statesman(game: Game, position: int, code: str, loyalty: int) -> Senator:
    return Senator.objects.create(
        game=game,
        faction=game.factions.get(position=position),
        family_name="Testius",
        statesman_name=f"Testius {code}",
        family=False,
        code=code,
        military=1,
        oratory=1,
        loyalty=loyalty,
        influence=1,
    )


@pytest.mark.django_db
@pytest.mark.parametrize(
    "position, code, expected_loyalty",
    [(1, "1a", 10), (2, "1a", 0), (2, "18a", 0), (2, "2a", 10), (3, "1a", 10)],
)
def test_statesman_has_zero_loyalty_only_when_sharing_faction_with_opponent(
    forum_game: Game, position: int, code: str, expected_loyalty: int
):
    # Arrange
    cato = _setup_statesman(forum_game, 2, "22a", 10)
    _setup_statesman(forum_game, position, code, 7)

    # Act
    public_game_state, _ = get_public_game_state(forum_game.id)

    # Assert
    senator = next(s for s in public_game_state["senators"] if s["id"] == cato.id)
    assert senator["loyalty"] == expected_loyalty


@pytest.mark.django_db
@pytest.mark.parametrize("roll, final_position", [(2, 1), (3, 2)])
def test_opposed_statesman_resists_persuasion_with_only_aligned_penalty(
    forum_game: Game, resolver: FakeRandomResolver, roll: int, final_position: int
):
    # Arrange
    forum_game.sub_phase = Game.SubPhase.PERSUASION_ATTEMPT
    forum_game.save()
    faction: Faction = forum_game.factions.get(position=1)
    faction.add_status_item(FactionStatusItem.CURRENT_INITIATIVE)
    faction.add_card("seduction")
    faction.save()
    persuader = Senator.objects.get(game=forum_game, family_name="Cornelius")
    persuader.oratory = 5
    persuader.influence = 4
    persuader.save()
    cato = _setup_statesman(forum_game, 2, "22a", 10)
    _setup_statesman(forum_game, 2, "1a", 7)
    resolver.dice_rolls = [roll]

    # Act
    AttemptPersuasionAction.execute(
        forum_game.id,
        faction.id,
        GameStateSnapshot(forum_game.id),
        {
            "Persuader": str(persuader.id),
            "Target": str(cato.id),
            "Talents": "0",
            "Seduction": True,
        },
        resolver,
    )

    # Assert
    cato.refresh_from_db()
    assert cato.faction == forum_game.factions.get(position=final_position)


@pytest.mark.django_db
@pytest.mark.parametrize("opponent_position, skipped", [(2, False), (3, True)])
def test_auto_skip_uses_reduced_loyalty_of_opposed_statesman(
    forum_game: Game,
    django_assert_num_queries,
    opponent_position: int,
    skipped: bool,
):
    # Arrange
    forum_game.sub_phase = Game.SubPhase.PERSUASION_ATTEMPT
    forum_game.save()
    faction: Faction = forum_game.factions.get(position=1)
    faction.add_status_item(FactionStatusItem.CURRENT_INITIATIVE)
    faction.save()
    Senator.objects.filter(game=forum_game).exclude(faction=faction).delete()
    faction.senators.update(oratory=5, influence=4, talents=0)
    _setup_statesman(forum_game, 2, "22a", 10)
    _setup_statesman(forum_game, opponent_position, "1a", 7)
    snapshot = GameStateSnapshot(forum_game.id)

    # Act
    with django_assert_num_queries(0):
        result = PersuasionAutoSkipEffect.validate(snapshot)

    # Assert
    assert result is skipped
