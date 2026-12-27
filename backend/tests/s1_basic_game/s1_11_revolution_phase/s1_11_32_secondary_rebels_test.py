from typing import Callable

import pytest
from rorapp.actions.declare_revolt import DeclareRevoltAction
from rorapp.actions.join_revolt import JoinRevoltAction
from rorapp.classes.concession import Concession
from rorapp.classes.random_resolver import FakeRandomResolver
from rorapp.effects.meta.effect_executor import execute_effects_and_manage_actions
from rorapp.game_state.game_state_snapshot import GameStateSnapshot
from rorapp.helpers.kill_senator import kill_senator
from rorapp.models import (
    AvailableAction,
    Campaign,
    Faction,
    Game,
    Legion,
    Log,
    Senator,
    War,
)

pytestmark = pytest.mark.usefixtures("civil_war_flag")


def _senator(game: Game, family_name: str) -> Senator:
    return Senator.objects.get(game=game, family_name=family_name)


def _add_war(game: Game) -> War:
    return War.objects.create(
        game=game,
        name="1st Punic War",
        index=0,
        land_strength=10,
        fleet_support=0,
        naval_strength=0,
        spoils=35,
        location="Sicilia",
        status=War.Status.ACTIVE,
    )


def _rebel_faction(campaign: Campaign) -> Faction:
    assert campaign.commander is not None and campaign.commander.faction is not None
    return campaign.commander.faction


def _declare(campaign: Campaign, resolver: FakeRandomResolver) -> None:
    faction = _rebel_faction(campaign)
    execute_effects_and_manage_actions(campaign.game_id, resolver)
    DeclareRevoltAction().execute(campaign.game_id, faction.id, {}, resolver)
    execute_effects_and_manage_actions(campaign.game_id, resolver)


def _join(
    campaign: Campaign, resolver: FakeRandomResolver, *family_names: str
) -> bool:
    game = campaign.game
    result = JoinRevoltAction().execute(
        game.id,
        _rebel_faction(campaign).id,
        {"Senators": [str(_senator(game, name).id) for name in family_names]},
        resolver,
    )
    execute_effects_and_manage_actions(game.id, resolver)
    return result.success


def _eligible_names(campaign: Campaign) -> set[str]:
    action = AvailableAction.objects.get(
        game=campaign.game, faction=_rebel_faction(campaign), base_name="Join revolt"
    )
    ids = [o["value"] for o in action.field_descriptors[0]["options"]]
    return set(
        Senator.objects.filter(id__in=ids).values_list("family_name", flat=True)
    )


@pytest.mark.django_db
def test_only_the_rebels_faction_decides_who_joins(
    land_victor: Campaign, resolver: FakeRandomResolver
):
    # Arrange
    game = land_victor.game

    # Act
    _declare(land_victor, resolver)

    # Assert
    snapshot = GameStateSnapshot(game.id)
    deciding = [
        f.id for f in snapshot.factions if JoinRevoltAction().is_allowed(snapshot, f.id)
    ]
    assert deciding == [_rebel_faction(land_victor).id]
    assert _eligible_names(land_victor) == {"Fabius", "Valerius", "Julius"}


@pytest.mark.django_db
def test_senators_who_join_become_rebels_and_leave_rome(
    land_victor: Campaign, resolver: FakeRandomResolver
):
    # Arrange
    game = land_victor.game
    _declare(land_victor, resolver)

    # Act
    _join(land_victor, resolver, "Fabius", "Julius")

    # Assert
    for name in ["Fabius", "Julius"]:
        senator = _senator(game, name)
        assert senator.rebel
        assert senator.location == "Italia"
    loyalist = _senator(game, "Valerius")
    assert not loyalist.rebel
    assert loyalist.location == "Rome"
    assert Log.objects.filter(
        game=game, text="Fabius and Julius joined the revolt."
    ).exists()


@pytest.mark.django_db
def test_every_senator_may_stay_loyal(
    land_victor: Campaign, resolver: FakeRandomResolver
):
    # Arrange
    game = land_victor.game
    _declare(land_victor, resolver)

    # Act
    _join(land_victor, resolver)

    # Assert
    assert list(
        Senator.objects.filter(game=game, rebel=True).values_list(
            "family_name", flat=True
        )
    ) == ["Cornelius"]
    assert Log.objects.filter(
        game=game,
        text="The other senators of Faction 1 stayed loyal to the State.",
    ).exists()
    game.refresh_from_db()
    assert game.phase != Game.Phase.REVOLUTION


@pytest.mark.django_db
def test_a_senator_of_another_faction_may_not_join(
    land_victor: Campaign, resolver: FakeRandomResolver
):
    # Arrange
    _declare(land_victor, resolver)

    # Act
    joined = _join(land_victor, resolver, "Manlius")

    # Assert
    assert not joined
    assert not _senator(land_victor.game, "Manlius").rebel


@pytest.mark.django_db
def test_a_captive_may_not_join(land_victor: Campaign, resolver: FakeRandomResolver):
    # Arrange
    game = land_victor.game
    captive = _senator(game, "Fabius")
    captive.captor = _add_war(game)
    captive.save()

    # Act
    _declare(land_victor, resolver)

    # Assert
    assert _eligible_names(land_victor) == {"Valerius", "Julius"}


@pytest.mark.django_db
def test_nobody_is_asked_to_join_when_no_senator_can(
    land_victor: Campaign, resolver: FakeRandomResolver
):
    # Arrange
    game = land_victor.game
    war = _add_war(game)
    Senator.objects.filter(
        game=game, family_name__in=["Fabius", "Valerius", "Julius"]
    ).update(captor=war)

    # Act
    _declare(land_victor, resolver)

    # Assert
    game.refresh_from_db()
    assert game.phase != Game.Phase.REVOLUTION


@pytest.mark.django_db
def test_joining_forfeits_concessions_knights_and_offices(
    land_victor: Campaign, resolver: FakeRandomResolver
):
    # Arrange
    game = land_victor.game
    censor = _senator(game, "Fabius")
    censor.add_title(Senator.Title.CENSOR)
    censor.add_concession(Concession.MINING)
    censor.knights = 2
    censor.save()
    _declare(land_victor, resolver)

    # Act
    _join(land_victor, resolver, "Fabius")

    # Assert
    censor.refresh_from_db()
    assert not censor.has_title(Senator.Title.CENSOR)
    assert censor.get_concessions() == []
    assert censor.knights == 0


@pytest.mark.django_db
def test_a_new_hrao_is_found_when_the_hrao_joins(
    land_victor: Campaign, resolver: FakeRandomResolver
):
    # Arrange
    game = land_victor.game
    consul = _senator(game, "Fabius")
    consul.add_title(Senator.Title.ROME_CONSUL)
    consul.add_title(Senator.Title.HRAO)
    consul.save()
    _declare(land_victor, resolver)

    # Act
    _join(land_victor, resolver, "Fabius")

    # Assert
    consul.refresh_from_db()
    assert not consul.has_title(Senator.Title.HRAO)
    hrao = Senator.objects.get(
        game=game, titles__contains=[Senator.Title.HRAO.value]
    )
    assert hrao.location == "Rome"


@pytest.mark.django_db
def test_a_proconsul_who_joins_leaves_his_army_to_the_senate(
    land_victor: Campaign, resolver: FakeRandomResolver
):
    # Arrange
    game = land_victor.game
    war = _add_war(game)
    proconsul = _senator(game, "Fabius")
    proconsul.location = war.location
    proconsul.add_title(Senator.Title.PROCONSUL)
    proconsul.save()
    army = Campaign.objects.create(game=game, war=war, commander=proconsul)
    Legion.objects.create(game=game, number=6, campaign=army)
    _declare(land_victor, resolver)

    # Act
    _join(land_victor, resolver, "Fabius")

    # Assert
    army.refresh_from_db()
    assert army.commander is None
    assert list(army.legions.values_list("number", flat=True)) == [6]
    proconsul.refresh_from_db()
    assert not proconsul.has_title(Senator.Title.PROCONSUL)
    assert proconsul.location == "Italia"


@pytest.mark.django_db
def test_veterans_of_a_senator_who_joins_desert_to_the_primary_rebel(
    land_victor: Campaign, resolver: FakeRandomResolver
):
    # Arrange
    game = land_victor.game
    Legion.objects.create(
        game=game, number=6, veteran=True, allegiance=_senator(game, "Fabius")
    )
    _declare(land_victor, resolver)

    # Act
    _join(land_victor, resolver, "Fabius")

    # Assert
    assert Legion.objects.get(game=game, number=6).campaign == land_victor


@pytest.mark.django_db
def test_everyone_who_joined_dies_when_the_revolt_fails(
    land_victor: Campaign, resolver: FakeRandomResolver
):
    # Arrange
    game = land_victor.game
    _declare(land_victor, resolver)
    _join(land_victor, resolver, "Fabius")

    # Act
    kill_senator(_senator(game, "Cornelius"))

    # Assert
    assert not _senator(game, "Fabius").alive
    assert _senator(game, "Valerius").alive
    assert Log.objects.filter(
        game=game, text="Fabius of Faction 1 was killed for joining the revolt."
    ).exists()


@pytest.mark.django_db
def test_everyone_who_joined_dies_in_a_senate_victory(
    revolt_battle: Callable[..., Campaign], resolver: FakeRandomResolver
):
    # Arrange
    army = revolt_battle(rebel_legions=[1], senate_legions=[5, 6, 7, 8, 9, 10])
    game = Game.objects.get(id=army.game_id)
    game.sub_phase = Game.SubPhase.START
    game.save()
    follower = _senator(game, "Valerius")
    follower.rebel = True
    follower.location = "Italia"
    follower.save()
    resolver.dice_rolls = [18]

    # Act
    execute_effects_and_manage_actions(game.id, resolver)

    # Assert
    follower.refresh_from_db()
    assert not follower.alive
