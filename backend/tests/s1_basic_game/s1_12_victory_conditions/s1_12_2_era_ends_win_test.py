import pytest
from rorapp.effects.meta.effect_executor import execute_effects_and_manage_actions
from rorapp.models import Faction, Game, Log, Senator


def _setup_era_ends_resolution(game: Game) -> None:
    game.phase = Game.Phase.FORUM
    game.sub_phase = Game.SubPhase.ERA_ENDS
    game.era_ends = True
    game.save()


@pytest.mark.django_db
def test_era_ends_sets_finished_on(basic_game: Game):
    # Arrange
    _setup_era_ends_resolution(basic_game)

    # Act
    execute_effects_and_manage_actions(basic_game.id)

    # Assert
    basic_game.refresh_from_db()
    assert basic_game.finished_on is not None


@pytest.mark.django_db
def test_era_ends_faction_with_most_influence_wins(basic_game: Game):
    # Arrange
    faction1: Faction = basic_game.factions.get(position=1)
    faction2: Faction = basic_game.factions.get(position=2)
    Senator.objects.filter(game=basic_game, faction=faction1).update(influence=10)
    Senator.objects.filter(game=basic_game, faction=faction2).update(influence=1)
    _setup_era_ends_resolution(basic_game)

    # Act
    execute_effects_and_manage_actions(basic_game.id)

    # Assert
    logs = Log.objects.filter(game=basic_game)
    assert any(faction1.display_name in log.text for log in logs)


@pytest.mark.django_db
def test_era_ends_tie_broken_by_individual_senator_influence(basic_game: Game):
    # Arrange
    faction1: Faction = basic_game.factions.get(position=1)
    faction2: Faction = basic_game.factions.get(position=2)
    Senator.objects.filter(game=basic_game, faction=faction1).update(influence=5)
    Senator.objects.filter(game=basic_game, faction=faction2).update(influence=5)
    senator = Senator.objects.filter(game=basic_game, faction=faction1).first()
    assert senator is not None
    senator.delete()
    Senator.objects.create(
        game=basic_game,
        faction=faction1,
        family_name="Tiebreaker",
        code="99",
        military=1,
        oratory=1,
        loyalty=1,
        influence=20,
    )
    _setup_era_ends_resolution(basic_game)

    # Act
    execute_effects_and_manage_actions(basic_game.id)

    # Assert
    logs = Log.objects.filter(game=basic_game)
    assert any(faction1.display_name in log.text for log in logs)


@pytest.mark.django_db
def test_era_ends_tie_broken_by_votes(basic_game: Game):
    # Arrange
    faction1: Faction = basic_game.factions.get(position=1)
    faction2: Faction = basic_game.factions.get(position=2)
    Senator.objects.filter(game=basic_game, faction=faction1).update(influence=5)
    Senator.objects.filter(game=basic_game, faction=faction2).update(influence=5)
    Senator.objects.filter(game=basic_game, faction=faction1).update(knights=3)
    Senator.objects.filter(game=basic_game, faction=faction2).update(knights=0)
    _setup_era_ends_resolution(basic_game)

    # Act
    execute_effects_and_manage_actions(basic_game.id)

    # Assert
    logs = Log.objects.filter(game=basic_game)
    assert any(faction1.display_name in log.text for log in logs)



@pytest.mark.django_db
def test_era_ends_vote_tie_break_excludes_senators_outside_rome(basic_game: Game):
    # Arrange
    faction1: Faction = basic_game.factions.get(position=1)
    faction2: Faction = basic_game.factions.get(position=2)
    Senator.objects.filter(game=basic_game).update(influence=0, oratory=1, knights=0)
    senator_in_rome = Senator.objects.get(game=basic_game, faction=faction1, code="1")
    senator_in_rome.influence = 10
    senator_in_rome.knights = 3
    senator_in_rome.save()
    senator_outside_rome = Senator.objects.get(game=basic_game, faction=faction2, code="5")
    senator_outside_rome.influence = 10
    senator_outside_rome.knights = 10
    senator_outside_rome.location = "Sicilia"
    senator_outside_rome.save()
    _setup_era_ends_resolution(basic_game)

    # Act
    execute_effects_and_manage_actions(basic_game.id)

    # Assert
    logs = Log.objects.filter(game=basic_game)
    assert any(
        log.text == f"The era has ended! {faction1.display_name} wins with 10 influence."
        for log in logs
    )


@pytest.mark.django_db
def test_era_ends_win_triggered_after_putting_rome_in_order(basic_game: Game):
    # Arrange
    game = basic_game
    game.phase = Game.Phase.FORUM
    game.sub_phase = Game.SubPhase.PUTTING_ROME_IN_ORDER
    game.era_ends = True
    game.save()

    # Act
    execute_effects_and_manage_actions(game.id)

    # Assert
    game.refresh_from_db()
    assert game.finished_on is not None


@pytest.mark.django_db
def test_era_ends_win_excludes_the_influence_of_rebels(basic_game: Game):
    # Arrange
    rebel_faction: Faction = basic_game.factions.get(position=1)
    loyal_faction: Faction = basic_game.factions.get(position=2)
    Senator.objects.filter(game=basic_game).update(influence=1)
    Senator.objects.filter(game=basic_game, faction=loyal_faction).update(influence=5)
    rebel = Senator.objects.filter(game=basic_game, faction=rebel_faction).first()
    assert rebel is not None
    rebel.influence = 50
    rebel.rebel = True
    rebel.location = "Italia"
    rebel.save()
    _setup_era_ends_resolution(basic_game)

    # Act
    execute_effects_and_manage_actions(basic_game.id)

    # Assert
    assert Log.objects.filter(
        game=basic_game,
        text__startswith=f"The era has ended! {loyal_faction.display_name} wins",
    ).exists()
