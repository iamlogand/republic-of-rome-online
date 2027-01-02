from typing import Callable, Sequence

import pytest
from rorapp.actions.declare_revolt import DeclareRevoltAction
from rorapp.actions.join_revolt import JoinRevoltAction
from rorapp.actions.play_statesman import PlayStatesmanAction
from rorapp.classes.concession import Concession
from rorapp.classes.random_resolver import FakeRandomResolver
from rorapp.engine import tick
from rorapp.game_state.game_state_snapshot import GameStateSnapshot
from rorapp.helpers.cold.kill_senator import kill_senator
from rorapp.helpers.hot.force_strength import force_strength
from rorapp.effects.helpers.cold.resolve_combat import resolve_combat
from rorapp.effects.helpers.cold.elect_governor import assign_governor
from rorapp.helpers.cold.provinces import province_static_fields
from rorapp.models import (
    AvailableAction,
    Campaign,
    Faction,
    Game,
    Legion,
    Log,
    Province,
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


def _govern_sicilia(game: Game, family_name: str) -> Province:
    province = Province.objects.create(
        game=game, name="Sicilia", developed=False, **province_static_fields("Sicilia")
    )
    assign_governor(province, _senator(game, family_name))
    return province


def _rebel_faction(campaign: Campaign) -> Faction:
    assert campaign.commander is not None and campaign.commander.faction is not None
    return campaign.commander.faction


def _declare(campaign: Campaign, resolver: FakeRandomResolver) -> None:
    faction = _rebel_faction(campaign)
    tick(campaign.game_id, resolver)
    DeclareRevoltAction.execute(
        campaign.game_id, faction.id, GameStateSnapshot(campaign.game_id), {}, resolver
    )
    tick(campaign.game_id, resolver)


def _join(
    campaign: Campaign, resolver: FakeRandomResolver, *family_names: str
) -> bool:
    game = campaign.game
    result = JoinRevoltAction.execute(
        game.id,
        _rebel_faction(campaign).id,
        GameStateSnapshot(game.id),
        {"Senators": [str(_senator(game, name).id) for name in family_names]},
        resolver,
    )
    tick(game.id, resolver)
    return result.success


def _lead_with_master_of_horse(
    add_land_victor: Callable[..., Campaign], legion_numbers: Sequence[int]
) -> Campaign:
    campaign = add_land_victor(
        "Cornelius", legion_numbers, master_of_horse_name="Fabius"
    )
    assert campaign.commander is not None
    campaign.commander.add_title(Senator.Title.DICTATOR)
    campaign.commander.save()
    faction = _rebel_faction(campaign)
    faction.treasury = 100
    faction.save()
    return campaign


def _revolt_strength(game: Game) -> int:
    return War.objects.get(game=game, primary_rebel__isnull=False).land_strength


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
        f.id for f in snapshot.factions if JoinRevoltAction.is_allowed(snapshot, f.id)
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
    tick(game.id, resolver)

    # Assert
    follower.refresh_from_db()
    assert not follower.alive


@pytest.mark.django_db
@pytest.mark.parametrize("legion_count", [5, 12])
def test_a_rebel_dictators_master_of_horse_adds_his_military_rating(
    add_land_victor: Callable[..., Campaign],
    resolver: FakeRandomResolver,
    legion_count: int,
):
    # Arrange
    campaign = _lead_with_master_of_horse(
        add_land_victor, list(range(1, legion_count + 1))
    )
    game = campaign.game
    _declare(campaign, resolver)

    # Act
    _join(campaign, resolver, "Fabius")

    # Assert
    master_of_horse = _senator(game, "Fabius")
    combined_military = _senator(game, "Cornelius").military + master_of_horse.military
    assert _revolt_strength(game) == force_strength(legion_count, combined_military)
    campaign.refresh_from_db()
    assert campaign.master_of_horse == master_of_horse
    assert master_of_horse.location == "Italia"
    assert not master_of_horse.has_title(Senator.Title.MASTER_OF_HORSE)


@pytest.mark.django_db
def test_a_master_of_horse_may_not_join_a_rebel_who_is_not_dictator(
    add_land_victor: Callable[..., Campaign], resolver: FakeRandomResolver
):
    # Arrange
    campaign = add_land_victor("Cornelius", [1, 2], master_of_horse_name="Fabius")

    # Act
    _declare(campaign, resolver)

    # Assert
    assert _eligible_names(campaign) == {"Valerius", "Julius"}


@pytest.mark.django_db
def test_the_revolt_weakens_when_the_rebel_master_of_horse_dies(
    add_land_victor: Callable[..., Campaign], resolver: FakeRandomResolver
):
    # Arrange
    campaign = _lead_with_master_of_horse(add_land_victor, list(range(1, 13)))
    game = campaign.game
    _declare(campaign, resolver)
    _join(campaign, resolver, "Fabius")

    # Act
    kill_senator(_senator(game, "Fabius"))

    # Assert
    rebel = _senator(game, "Cornelius")
    assert rebel.rebel
    assert _revolt_strength(game) == force_strength(12, rebel.military)


@pytest.mark.django_db
def test_the_rebel_master_of_horse_never_returns_to_rome_when_the_revolt_fails(
    add_land_victor: Callable[..., Campaign], resolver: FakeRandomResolver
):
    # Arrange
    campaign = _lead_with_master_of_horse(add_land_victor, [1, 2, 3])
    game = campaign.game
    _declare(campaign, resolver)
    _join(campaign, resolver, "Fabius")

    # Act
    kill_senator(_senator(game, "Cornelius"))

    # Assert
    assert not _senator(game, "Fabius").alive
    assert not Log.objects.filter(
        game=game, text__contains="Fabius returned to Rome"
    ).exists()


@pytest.mark.django_db
def test_a_mortality_chit_can_kill_the_rebel_master_of_horse_in_battle(
    revolt_battle: Callable[..., Campaign], resolver: FakeRandomResolver
):
    # Arrange
    army = revolt_battle(
        rebel_legions=[1, 2, 3, 4], senate_legions=[5, 6, 7, 8, 9, 10]
    )
    game = Game.objects.get(id=army.game_id)
    master_of_horse = _senator(game, "Fabius")
    master_of_horse.rebel = True
    master_of_horse.location = "Italia"
    master_of_horse.save()
    Campaign.objects.filter(commander__rebel=True).update(
        master_of_horse=master_of_horse
    )
    assert army.war is not None and army.commander is not None
    senate_strength = force_strength(6, army.commander.military)
    resolver.dice_rolls = [12 - senate_strength + army.war.land_strength]
    resolver.mortality_chits = [[master_of_horse.code]]

    # Act
    resolve_combat(game.id, army.id, resolver)

    # Assert
    master_of_horse.refresh_from_db()
    assert not master_of_horse.alive
    rebel = _senator(game, "Cornelius")
    surviving_legions = Legion.objects.filter(
        campaign__commander=rebel, destroyed=False
    )
    assert _revolt_strength(game) == force_strength(
        sum(l.strength for l in surviving_legions), rebel.military
    )


@pytest.mark.django_db
def test_the_revolt_strengthens_when_the_master_of_horse_becomes_a_statesman(
    add_land_victor: Callable[..., Campaign], resolver: FakeRandomResolver
):
    # Arrange
    campaign = _lead_with_master_of_horse(add_land_victor, list(range(1, 13)))
    game = campaign.game
    _declare(campaign, resolver)
    _join(campaign, resolver, "Fabius")
    game.refresh_from_db()
    game.phase = Game.Phase.REVOLUTION
    game.sub_phase = Game.SubPhase.PLAY_STATESMEN_CONCESSIONS
    game.save()
    faction = Faction.objects.get(id=_rebel_faction(campaign).id)
    faction.cards = ["statesman:2a"]
    faction.status_items = []
    faction.save()

    # Act
    result = PlayStatesmanAction.execute(
        game.id,
        faction.id,
        GameStateSnapshot(game.id),
        {"Statesman": "statesman:2a"},
        resolver,
    )

    # Assert
    assert result.success
    combined_military = (
        _senator(game, "Cornelius").military + _senator(game, "Fabius").military
    )
    assert _revolt_strength(game) == force_strength(12, combined_military)


@pytest.mark.django_db
def test_a_governor_who_joins_keeps_his_province_and_stays_there(
    land_victor: Campaign, resolver: FakeRandomResolver
):
    # Arrange
    game = land_victor.game
    province = _govern_sicilia(game, "Fabius")
    _declare(land_victor, resolver)

    # Act
    joined = _join(land_victor, resolver, "Fabius", "Julius")

    # Assert
    assert joined
    governor = _senator(game, "Fabius")
    province.refresh_from_db()
    assert governor.rebel
    assert governor.location == "Sicilia"
    assert province.governor == governor
    assert province.term == 3
    assert _senator(game, "Julius").location == "Italia"


@pytest.mark.django_db
def test_a_rebel_governors_province_falls_vacant_when_the_revolt_fails(
    land_victor: Campaign, resolver: FakeRandomResolver
):
    # Arrange
    game = land_victor.game
    province = _govern_sicilia(game, "Fabius")
    _declare(land_victor, resolver)
    _join(land_victor, resolver, "Fabius")

    # Act
    kill_senator(_senator(game, "Cornelius"))

    # Assert
    province.refresh_from_db()
    assert province.governor is None
    assert not _senator(game, "Fabius").alive
