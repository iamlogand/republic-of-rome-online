from typing import Callable, List, Sequence

import pytest
from rorapp.actions.attack_war import AttackWarAction
from rorapp.classes.random_resolver import FakeRandomResolver
from rorapp.engine import tick
from rorapp.game_state.game_state_snapshot import GameStateSnapshot
from rorapp.helpers.hot.force_strength import force_strength
from rorapp.models import (
    AvailableAction,
    Campaign,
    Fleet,
    Game,
    Legion,
    Log,
    Senator,
    War,
)


@pytest.fixture
def rebel_army(revolt_battle: Callable[..., Campaign]) -> Campaign:
    senate_army = revolt_battle(
        rebel_legions=[1, 2, 3, 4, 5, 6], senate_legions=[7, 8]
    )
    game = senate_army.game
    Fleet.objects.create(game=game, number=1)
    Fleet.objects.create(game=game, number=2, campaign=senate_army)
    return Campaign.objects.get(game=game, commander__rebel=True)


def _add_war(game: Game, name: str, **overrides: int) -> War:
    strengths = {"land_strength": 5, "fleet_support": 0, "naval_strength": 0}
    return War.objects.create(
        game=game,
        name=name,
        index=0,
        spoils=10,
        location="Sicilia",
        status=War.Status.ACTIVE,
        **{**strengths, **overrides},
    )


def _seize_power(army: Campaign, resolver: FakeRandomResolver, coup: bool) -> Game:
    game = Game.objects.get(id=army.game_id)
    if coup:
        game.rebel_defeated_senate = True
    else:
        game.state_treasury = -1
    game.save()
    tick(game.id, resolver)
    game.refresh_from_db()
    return game


def _rebel(game: Game) -> Senator:
    return Senator.objects.get(game=game, family_name="Cornelius")


def _attack(
    war: War, resolver: FakeRandomResolver, modified_result: int
) -> bool:
    game = war.game
    rebel = _rebel(game)
    assert rebel.faction_id is not None
    army = Campaign.objects.get(game=game, commander=rebel)
    units = (
        army.fleets.count()
        if war.naval_strength
        else sum(l.strength for l in army.legions.all())
    )
    enemy_strength = war.naval_strength or war.land_strength
    resolver.dice_rolls = [
        modified_result - force_strength(units, rebel.military) + enemy_strength
    ]
    result = AttackWarAction.execute(
        game.id,
        rebel.faction_id,
        GameStateSnapshot(game.id),
        {"War": str(war.id)},
        resolver,
    )
    tick(game.id, resolver)
    return result.success


def _attackable_names(game: Game) -> List[str]:
    action = AvailableAction.objects.get(game=game, base_name="Attack war")
    ids: Sequence[int] = [o["value"] for o in action.field_descriptors[0]["options"]]
    return list(
        War.objects.filter(id__in=ids).order_by("name").values_list("name", flat=True)
    )


def _add_four_wars(game: Game) -> List[War]:
    return [_add_war(game, f"War {i}") for i in range(4)]


@pytest.mark.django_db
def test_the_rebel_takes_every_legion_and_fleet(
    rebel_army: Campaign, resolver: FakeRandomResolver
):
    # Arrange
    game = rebel_army.game
    _add_four_wars(game)

    # Act
    _seize_power(rebel_army, resolver, coup=True)

    # Assert
    assert Campaign.objects.get(game=game, dissolved=False) == rebel_army
    assert rebel_army.legions.count() == 8
    assert rebel_army.fleets.count() == 2
    commander = Senator.objects.get(game=game, family_name="Manlius")
    assert commander.location == "Rome"
    assert not commander.has_title(Senator.Title.PROCONSUL)


@pytest.mark.django_db
def test_only_the_rebels_faction_chooses_the_next_war(
    rebel_army: Campaign, resolver: FakeRandomResolver
):
    # Arrange
    _add_four_wars(rebel_army.game)

    # Act
    game = _seize_power(rebel_army, resolver, coup=True)

    # Assert
    action = AvailableAction.objects.get(game=game, base_name="Attack war")
    assert action.faction == _rebel(game).faction
    assert _attackable_names(game) == ["War 0", "War 1", "War 2", "War 3"]


@pytest.mark.django_db
def test_wars_that_need_more_fleet_support_cannot_be_attacked(
    rebel_army: Campaign, resolver: FakeRandomResolver
):
    # Arrange
    wars = _add_four_wars(rebel_army.game)
    distant_war = _add_war(rebel_army.game, "Distant War", fleet_support=3)
    game = _seize_power(rebel_army, resolver, coup=True)

    # Act
    attacked = _attack(distant_war, resolver, 18)

    # Assert
    assert not attacked
    assert _attackable_names(game) == [w.name for w in wars]


@pytest.mark.django_db
@pytest.mark.parametrize("coup", [True, False])
def test_the_rebel_wins_once_fewer_than_four_wars_are_active(
    rebel_army: Campaign, resolver: FakeRandomResolver, coup: bool
):
    # Arrange
    wars = _add_four_wars(rebel_army.game)
    game = _seize_power(rebel_army, resolver, coup)

    # Act
    _attack(wars[2], resolver, 18)

    # Assert
    game.refresh_from_db()
    assert game.finished_on is not None
    assert Log.objects.filter(
        game=game,
        text="Game over! Cornelius' victories left only 3 ongoing wars, so Faction 1 "
        "wins.",
    ).exists()


@pytest.mark.django_db
def test_the_rebel_attacks_again_while_four_or_more_wars_are_active(
    rebel_army: Campaign, resolver: FakeRandomResolver
):
    # Arrange
    wars = _add_four_wars(rebel_army.game)
    wars.append(_add_war(rebel_army.game, "War 4"))
    game = _seize_power(rebel_army, resolver, coup=True)

    # Act
    _attack(wars[0], resolver, 18)

    # Assert
    game.refresh_from_db()
    assert game.finished_on is None
    assert _attackable_names(game) == ["War 1", "War 2", "War 3", "War 4"]
    rebel_army.refresh_from_db()
    assert rebel_army.commander == _rebel(game)
    assert rebel_army.legions.exists()


@pytest.mark.django_db
def test_everyone_loses_when_the_rebel_fails_to_win_a_battle(
    rebel_army: Campaign, resolver: FakeRandomResolver
):
    # Arrange
    wars = _add_four_wars(rebel_army.game)
    game = _seize_power(rebel_army, resolver, coup=True)

    # Act
    _attack(wars[0], resolver, 10)

    # Assert
    game.refresh_from_db()
    assert game.finished_on is not None
    assert Log.objects.filter(
        game=game,
        text="Game over! With 4 wars still ongoing, Cornelius could not hold Rome and "
        "the Republic collapsed.",
    ).exists()


@pytest.mark.django_db
def test_everyone_loses_when_the_rebel_cannot_attack_any_war(
    rebel_army: Campaign, resolver: FakeRandomResolver
):
    # Arrange
    for index in range(4):
        _add_war(rebel_army.game, f"War {index}", fleet_support=3)

    # Act
    game = _seize_power(rebel_army, resolver, coup=True)

    # Assert
    assert game.finished_on is not None
    assert Log.objects.filter(
        game=game, text__contains="Cornelius could not hold Rome"
    ).exists()


@pytest.mark.django_db
def test_a_naval_victory_lets_the_rebel_fight_the_land_battle(
    rebel_army: Campaign, resolver: FakeRandomResolver
):
    # Arrange
    game = rebel_army.game
    for index in range(3):
        _add_war(game, f"War {index}", fleet_support=3)
    naval_war = _add_war(game, "Naval War", naval_strength=2, fleet_support=1)
    _seize_power(rebel_army, resolver, coup=True)

    # Act
    _attack(naval_war, resolver, 18)

    # Assert
    game.refresh_from_db()
    naval_war.refresh_from_db()
    assert game.finished_on is None
    assert naval_war.naval_strength == 0
    assert _attackable_names(game) == ["Naval War"]
    assert _attack(naval_war, resolver, 18)
    game.refresh_from_db()
    assert game.finished_on is not None


@pytest.mark.django_db
def test_a_rebel_who_dies_in_the_last_battle_still_wins_after_bankruptcy(
    rebel_army: Campaign, resolver: FakeRandomResolver
):
    # Arrange
    wars = _add_four_wars(rebel_army.game)
    game = _seize_power(rebel_army, resolver, coup=False)
    resolver.mortality_chits = [[_rebel(game).code]]

    # Act
    _attack(wars[0], resolver, 14)

    # Assert
    game.refresh_from_db()
    assert not _rebel(game).alive
    assert game.finished_on is not None
    assert Log.objects.filter(game=game, text__endswith="so Faction 1 wins.").exists()


@pytest.mark.django_db
def test_the_game_continues_when_the_coup_leader_dies_in_the_last_battle(
    rebel_army: Campaign, resolver: FakeRandomResolver
):
    # Arrange
    wars = _add_four_wars(rebel_army.game)
    game = _seize_power(rebel_army, resolver, coup=True)
    resolver.mortality_chits = [[_rebel(game).code]]

    # Act
    _attack(wars[0], resolver, 14)

    # Assert
    game.refresh_from_db()
    assert not _rebel(game).alive
    assert game.finished_on is None
    assert game.sub_phase != Game.SubPhase.REBEL_END_GAME
    assert not game.coup_succeeded
    assert not Legion.objects.filter(game=game, campaign__isnull=False).exists()
    assert not War.objects.filter(
        game=game, primary_rebel__isnull=False, status=War.Status.ACTIVE
    ).exists()


@pytest.mark.django_db
def test_a_consul_for_life_wins_when_the_coup_leader_dies_in_the_last_battle(
    rebel_army: Campaign, resolver: FakeRandomResolver
):
    # Arrange
    wars = _add_four_wars(rebel_army.game)
    game = _seize_power(rebel_army, resolver, coup=True)
    consul_for_life = Senator.objects.get(game=game, family_name="Manlius")
    consul_for_life.add_title(Senator.Title.CONSUL_FOR_LIFE)
    consul_for_life.save()
    assert consul_for_life.faction is not None
    resolver.mortality_chits = [[_rebel(game).code]]

    # Act
    _attack(wars[0], resolver, 14)

    # Assert
    game.refresh_from_db()
    assert game.finished_on is not None
    assert Log.objects.filter(
        game=game,
        text="Game over! Manlius ruled on as Consul for Life after the death of "
        f"Cornelius, so {consul_for_life.faction.display_name} wins.",
    ).exists()


@pytest.mark.django_db
def test_everyone_loses_when_the_rebel_dies_with_four_wars_left(
    rebel_army: Campaign, resolver: FakeRandomResolver
):
    # Arrange
    wars = _add_four_wars(rebel_army.game)
    _add_war(rebel_army.game, "War 4")
    game = _seize_power(rebel_army, resolver, coup=False)
    resolver.mortality_chits = [[_rebel(game).code]]

    # Act
    _attack(wars[0], resolver, 14)

    # Assert
    game.refresh_from_db()
    assert game.finished_on is not None
    assert Log.objects.filter(
        game=game, text__contains="Cornelius could not hold Rome"
    ).exists()


@pytest.mark.django_db
def test_the_rebel_master_of_horse_can_die_fighting_another_war(
    rebel_army: Campaign, resolver: FakeRandomResolver
):
    # Arrange
    game = rebel_army.game
    wars = _add_four_wars(game)
    _add_war(game, "War 4")
    master_of_horse = Senator.objects.get(game=game, family_name="Fabius")
    master_of_horse.rebel = True
    master_of_horse.location = "Italia"
    master_of_horse.save()
    rebel_army.master_of_horse = master_of_horse
    rebel_army.save()
    _seize_power(rebel_army, resolver, coup=True)
    resolver.mortality_chits = [[master_of_horse.code]]

    # Act
    _attack(wars[0], resolver, 14 - master_of_horse.military)

    # Assert
    game.refresh_from_db()
    master_of_horse.refresh_from_db()
    assert not master_of_horse.alive
    assert game.finished_on is None
    assert len(_attackable_names(game)) == 4
