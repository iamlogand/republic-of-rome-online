from typing import Callable

import pytest
from rorapp.actions.declare_revolt import DeclareRevoltAction
from rorapp.actions.lay_down_command import LayDownCommandAction
from rorapp.actions.sway_the_legions import SwayTheLegionsAction
from rorapp.classes.game_effect_item import GameEffect
from rorapp.classes.random_resolver import FakeRandomResolver
from rorapp.effects.meta.effect_executor import execute_effects_and_manage_actions
from rorapp.game_state.game_state_snapshot import GameStateSnapshot
from rorapp.models import Campaign, Game, Legion, Log, Senator


def _sway(campaign: Campaign, resolver: FakeRandomResolver, bribed=()):
    game = campaign.game
    execute_effects_and_manage_actions(game.id, resolver)
    commander = campaign.commander
    assert commander is not None and commander.faction_id is not None
    return SwayTheLegionsAction().execute(
        game.id,
        commander.faction_id,
        {"Legions to bribe": [str(l.id) for l in bribed]},
        resolver,
    )


@pytest.mark.django_db
def test_legions_rolling_five_or_more_follow_the_commander(
    add_land_victor: Callable[..., Campaign], resolver: FakeRandomResolver
):
    # Arrange
    campaign = add_land_victor("Cornelius", [1, 2, 3])
    resolver.dice_rolls = [5, 6, 5]

    # Act
    _sway(campaign, resolver)

    # Assert
    assert Legion.objects.filter(game=campaign.game, campaign=campaign).count() == 3
    assert Log.objects.filter(
        game=campaign.game,
        text="Cornelius attempted to sway his legions. All agreed to follow him.",
    ).exists()


@pytest.mark.django_db
def test_legions_rolling_below_five_return_to_the_reserve(
    add_land_victor: Callable[..., Campaign], resolver: FakeRandomResolver
):
    # Arrange
    campaign = add_land_victor("Cornelius", [1, 2, 3])
    resolver.dice_rolls = [4, 5, 1]

    # Act
    _sway(campaign, resolver)

    # Assert
    remaining = Legion.objects.filter(game=campaign.game, campaign=campaign)
    assert [l.number for l in remaining] == [2]
    assert Legion.objects.filter(game=campaign.game, campaign__isnull=True).count() == 2


@pytest.mark.django_db
def test_a_bribed_legion_follows_on_a_four(
    add_land_victor: Callable[..., Campaign], resolver: FakeRandomResolver
):
    # Arrange
    campaign = add_land_victor("Cornelius", [1, 2])
    commander = campaign.commander
    assert commander is not None
    commander.talents = 1
    commander.save()
    bribed = Legion.objects.filter(game=campaign.game, number=1)
    resolver.dice_rolls = [4, 4]

    # Act
    _sway(campaign, resolver, bribed=bribed)

    # Assert
    remaining = Legion.objects.filter(game=campaign.game, campaign=campaign)
    assert [l.number for l in remaining] == [1]
    commander.refresh_from_db()
    assert commander.talents == 0
    assert Log.objects.filter(
        game=campaign.game,
        text="Cornelius attempted to sway his legions, spending 1T. 1 legion (I) "
        "agreed to follow him while 1 legion (II) refused and returned to the "
        "reserve forces.",
    ).exists()


@pytest.mark.django_db
def test_evil_omens_make_legions_less_likely_to_follow(
    add_land_victor: Callable[..., Campaign], resolver: FakeRandomResolver
):
    # Arrange
    campaign = add_land_victor("Cornelius", [1, 2, 3])
    game = campaign.game
    game.add_effect(GameEffect.EVIL_OMENS)
    game.save()
    commander = campaign.commander
    assert commander is not None
    commander.talents = 1
    commander.save()
    resolver.dice_rolls = [5, 6, 5]

    # Act
    _sway(campaign, resolver, bribed=Legion.objects.filter(game=game, number=1))

    # Assert
    remaining = Legion.objects.filter(game=game, campaign=campaign)
    assert sorted(l.number for l in remaining) == [1, 2]


@pytest.mark.django_db
@pytest.mark.parametrize(
    "omens, chance, chance_bribed", [(0, 33, 50), (1, 17, 33), (3, 0, 0)]
)
def test_the_offered_chances_account_for_evil_omens(
    land_victor: Campaign,
    resolver: FakeRandomResolver,
    omens: int,
    chance: int,
    chance_bribed: int,
):
    # Arrange
    game = land_victor.game
    for _ in range(omens):
        game.add_effect(GameEffect.EVIL_OMENS)
    game.save()
    execute_effects_and_manage_actions(game.id, resolver)
    commander = land_victor.commander
    assert commander is not None and commander.faction_id is not None

    # Act
    schema = SwayTheLegionsAction().get_schema(
        GameStateSnapshot(game.id), commander.faction_id
    )

    # Assert
    assert schema[0].context["chance"] == chance
    assert schema[0].context["chance_bribed"] == chance_bribed


@pytest.mark.django_db
def test_veteran_owing_allegiance_to_the_commander_does_not_roll(
    add_land_victor: Callable[..., Campaign], resolver: FakeRandomResolver
):
    # Arrange
    campaign = add_land_victor("Cornelius", [1, 2])
    veteran = Legion.objects.get(game=campaign.game, number=1)
    veteran.veteran = True
    veteran.allegiance = campaign.commander
    veteran.save()
    resolver.dice_rolls = [1]

    # Act
    _sway(campaign, resolver)

    # Assert
    remaining = Legion.objects.filter(game=campaign.game, campaign=campaign)
    assert [l.number for l in remaining] == [1]
    assert Log.objects.filter(
        game=campaign.game,
        text="Cornelius attempted to sway his legions. 1 legion (I) agreed to "
        "follow him while 1 legion (II) refused and returned to the reserve "
        "forces.",
    ).exists()


@pytest.mark.django_db
def test_veteran_owing_allegiance_elsewhere_must_roll(
    add_land_victor: Callable[..., Campaign], resolver: FakeRandomResolver
):
    # Arrange
    campaign = add_land_victor("Cornelius", [1])
    veteran = Legion.objects.get(game=campaign.game, number=1)
    veteran.veteran = True
    veteran.allegiance = Senator.objects.get(game=campaign.game, family_name="Manlius")
    veteran.save()
    resolver.dice_rolls = [1]

    # Act
    _sway(campaign, resolver)

    # Assert
    assert Legion.objects.filter(game=campaign.game, campaign=campaign).count() == 0
    assert Log.objects.filter(
        game=campaign.game,
        text="Cornelius attempted to sway his legions. All refused to follow him and "
        "returned to the reserve forces.",
    ).exists()


@pytest.mark.django_db
def test_bribes_are_limited_to_available_talents(
    add_land_victor: Callable[..., Campaign], resolver: FakeRandomResolver
):
    # Arrange
    campaign = add_land_victor("Cornelius", [1, 2])
    bribed = Legion.objects.filter(game=campaign.game)

    # Act
    result = _sway(campaign, resolver, bribed=bribed)

    # Assert
    assert result.success == False
    assert Legion.objects.filter(game=campaign.game, campaign=campaign).count() == 2


@pytest.mark.django_db
def test_master_of_horse_pays_when_the_commander_runs_out(
    add_land_victor: Callable[..., Campaign], resolver: FakeRandomResolver
):
    # Arrange
    campaign = add_land_victor("Cornelius", [1, 2], master_of_horse_name="Fabius")
    commander = campaign.commander
    master_of_horse = campaign.master_of_horse
    assert commander is not None and master_of_horse is not None
    commander.talents = 1
    commander.save()
    master_of_horse.talents = 3
    master_of_horse.save()
    resolver.dice_rolls = [4, 4]

    # Act
    _sway(campaign, resolver, bribed=Legion.objects.filter(game=campaign.game))

    # Assert
    commander.refresh_from_db()
    master_of_horse.refresh_from_db()
    assert commander.talents == 0
    assert master_of_horse.talents == 2
    assert Legion.objects.filter(game=campaign.game, campaign=campaign).count() == 2


@pytest.mark.django_db
def test_legions_may_only_be_swayed_once(
    add_land_victor: Callable[..., Campaign], resolver: FakeRandomResolver
):
    # Arrange
    campaign = add_land_victor("Cornelius", [1, 2])
    resolver.dice_rolls = [5, 5]
    _sway(campaign, resolver)
    execute_effects_and_manage_actions(campaign.game.id, resolver)
    commander = campaign.commander
    assert commander is not None and commander.faction_id is not None

    # Act
    faction = SwayTheLegionsAction().is_allowed(
        GameStateSnapshot(campaign.game.id), commander.faction_id
    )

    # Assert
    assert faction is None


@pytest.mark.django_db
def test_a_victor_who_may_not_declare_may_not_sway_legions(
    add_land_victor: Callable[..., Campaign], resolver: FakeRandomResolver
):
    # Arrange
    stronger = add_land_victor("Cornelius", [1, 2, 3, 4, 5])
    weaker = add_land_victor("Manlius", [6, 7, 8, 9, 10])
    game = stronger.game
    execute_effects_and_manage_actions(game.id, resolver)
    assert stronger.commander is not None and stronger.commander.faction_id
    DeclareRevoltAction().execute(
        game.id, stronger.commander.faction_id, {}, resolver
    )
    execute_effects_and_manage_actions(game.id, resolver)
    assert weaker.commander is not None and weaker.commander.faction_id

    # Act
    faction = SwayTheLegionsAction().is_allowed(
        GameStateSnapshot(game.id), weaker.commander.faction_id
    )

    # Assert
    assert faction is None


@pytest.mark.django_db
def test_a_commander_who_lays_down_command_may_sway_again_next_turn(
    land_victor: Campaign, resolver: FakeRandomResolver
):
    # Arrange
    game = land_victor.game
    commander = land_victor.commander
    assert commander is not None and commander.faction_id is not None
    resolver.dice_rolls = [5, 5, 5, 5, 5]
    _sway(land_victor, resolver)

    # Act
    LayDownCommandAction().execute(game.id, commander.faction_id, {}, resolver)
    execute_effects_and_manage_actions(game.id, resolver)

    # Assert
    game.refresh_from_db()
    assert game.phase != Game.Phase.REVOLUTION
    commander.refresh_from_db()
    assert not commander.has_status_item(Senator.StatusItem.SWAYED_LEGIONS)


@pytest.mark.django_db
def test_refusing_legions_are_logged(
    add_land_victor: Callable[..., Campaign], resolver: FakeRandomResolver
):
    # Arrange
    campaign = add_land_victor("Cornelius", [1, 2, 3])
    resolver.dice_rolls = [1, 1, 5]

    # Act
    _sway(campaign, resolver)

    # Assert
    assert Log.objects.filter(
        game=campaign.game,
        text="Cornelius attempted to sway his legions. 1 legion (III) agreed to "
        "follow him while 2 legions (I and II) refused and returned to the "
        "reserve forces.",
    ).exists()
