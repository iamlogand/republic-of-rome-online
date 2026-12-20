import pytest
from rorapp.classes.faction_status_item import FactionStatusItem
from rorapp.classes.random_resolver import FakeRandomResolver
from rorapp.effects.meta.effect_executor import execute_effects_and_manage_actions
from rorapp.models import Faction, Game, Measure, Senator, War
from tests.helpers import create_test_motion


def _senators(game: Game) -> list:
    return list(Senator.objects.filter(game=game, alive=True).order_by("id"))


@pytest.mark.django_db
def test_senator_with_35_influence_becomes_consul_for_life(
    senate_game: Game, resolver: FakeRandomResolver
):
    # Arrange
    game = senate_game
    senator = _senators(game)[0]
    senator.influence = 35
    senator.save()

    # Act
    execute_effects_and_manage_actions(game.id, resolver)

    # Assert
    senator.refresh_from_db()
    game.refresh_from_db()
    assert senator.has_title(Senator.Title.CONSUL_FOR_LIFE)
    assert game.consul_for_life_appointed


@pytest.mark.django_db
def test_senator_with_34_influence_is_not_appointed(
    senate_game: Game, resolver: FakeRandomResolver
):
    # Arrange
    game = senate_game
    senator = _senators(game)[0]
    senator.influence = 34
    senator.save()

    # Act
    execute_effects_and_manage_actions(game.id, resolver)

    # Assert
    senator.refresh_from_db()
    assert not senator.has_title(Senator.Title.CONSUL_FOR_LIFE)


@pytest.mark.django_db
def test_appointment_happens_outside_the_senate_phase(
    basic_game: Game, resolver: FakeRandomResolver
):
    # Arrange
    game = basic_game
    game.phase = Game.Phase.REVENUE
    game.sub_phase = Game.SubPhase.REDISTRIBUTION
    game.save()
    senator = _senators(game)[0]
    senator.influence = 35
    senator.save()

    # Act
    execute_effects_and_manage_actions(game.id, resolver)

    # Assert
    senator.refresh_from_db()
    assert senator.has_title(Senator.Title.CONSUL_FOR_LIFE)


@pytest.mark.django_db
def test_senator_outside_rome_is_not_appointed(
    senate_game: Game, resolver: FakeRandomResolver
):
    # Arrange
    game = senate_game
    senator = _senators(game)[0]
    senator.influence = 40
    senator.location = "Sicilia"
    senator.save()

    # Act
    execute_effects_and_manage_actions(game.id, resolver)

    # Assert
    senator.refresh_from_db()
    assert not senator.has_title(Senator.Title.CONSUL_FOR_LIFE)


@pytest.mark.django_db
def test_unaligned_senator_is_not_appointed(
    senate_game: Game, resolver: FakeRandomResolver
):
    # Arrange
    game = senate_game
    senator = _senators(game)[0]
    senator.influence = 40
    senator.faction = None
    senator.save()

    # Act
    execute_effects_and_manage_actions(game.id, resolver)

    # Assert
    senator.refresh_from_db()
    assert not senator.has_title(Senator.Title.CONSUL_FOR_LIFE)


@pytest.mark.django_db
def test_highest_influence_wins_when_two_senators_qualify(
    senate_game: Game, resolver: FakeRandomResolver
):
    # Arrange
    game = senate_game
    senators = _senators(game)
    senators[0].influence = 36
    senators[0].save()
    senators[1].influence = 40
    senators[1].save()

    # Act
    execute_effects_and_manage_actions(game.id, resolver)

    # Assert
    senators[0].refresh_from_db()
    senators[1].refresh_from_db()
    assert not senators[0].has_title(Senator.Title.CONSUL_FOR_LIFE)
    assert senators[1].has_title(Senator.Title.CONSUL_FOR_LIFE)


@pytest.mark.django_db
def test_influence_tie_broken_by_combined_faction_influence(
    senate_game: Game, resolver: FakeRandomResolver
):
    # Arrange
    game = senate_game
    faction1: Faction = game.factions.get(position=1)
    faction2: Faction = game.factions.get(position=2)
    Senator.objects.filter(game=game, faction=faction1).update(influence=1)
    Senator.objects.filter(game=game, faction=faction2).update(influence=10)
    weaker = Senator.objects.filter(game=game, faction=faction1).order_by("id").first()
    stronger = Senator.objects.filter(game=game, faction=faction2).order_by("id").first()
    assert weaker is not None and stronger is not None
    weaker.influence = 35
    weaker.save()
    stronger.influence = 35
    stronger.save()

    # Act
    execute_effects_and_manage_actions(game.id, resolver)

    # Assert
    weaker.refresh_from_db()
    stronger.refresh_from_db()
    assert not weaker.has_title(Senator.Title.CONSUL_FOR_LIFE)
    assert stronger.has_title(Senator.Title.CONSUL_FOR_LIFE)


@pytest.mark.django_db
def test_influence_tie_excludes_captive_influence_from_faction_total(
    senate_game: Game, resolver: FakeRandomResolver
):
    # Arrange
    game = senate_game
    faction1: Faction = game.factions.get(position=1)
    faction2: Faction = game.factions.get(position=2)
    Senator.objects.filter(game=game, faction=faction1).update(influence=1)
    Senator.objects.filter(game=game, faction=faction2).update(influence=10)
    weaker, captive = list(
        Senator.objects.filter(game=game, faction=faction1).order_by("id")[:2]
    )
    stronger = Senator.objects.filter(game=game, faction=faction2).order_by("id")[0]
    weaker.influence = 35
    weaker.save()
    stronger.influence = 35
    stronger.save()
    war = War.objects.create(
        game=game,
        name="1st Punic War",
        series_name="Punic",
        index=0,
        land_strength=10,
        fleet_support=5,
        naval_strength=0,
        spoils=35,
        location="Sicilia",
        status=War.Status.ACTIVE,
    )
    captive.influence = 30
    captive.captor = war
    captive.location = war.location
    captive.save()

    # Act
    execute_effects_and_manage_actions(game.id, resolver)

    # Assert
    stronger.refresh_from_db()
    assert stronger.has_title(Senator.Title.CONSUL_FOR_LIFE)


@pytest.mark.django_db
def test_appointment_supersedes_an_elected_consul_for_life(
    senate_game: Game, resolver: FakeRandomResolver
):
    # Arrange
    game = senate_game
    senators = _senators(game)
    elected = senators[0]
    elected.add_title(Senator.Title.CONSUL_FOR_LIFE)
    elected.save()
    appointee = senators[1]
    appointee.influence = 35
    appointee.save()

    # Act
    execute_effects_and_manage_actions(game.id, resolver)

    # Assert
    elected.refresh_from_db()
    appointee.refresh_from_db()
    assert not elected.has_title(Senator.Title.CONSUL_FOR_LIFE)
    assert appointee.has_title(Senator.Title.CONSUL_FOR_LIFE)


@pytest.mark.django_db
def test_appointed_consul_for_life_is_not_displaced_by_a_later_qualifier(
    senate_game: Game, resolver: FakeRandomResolver
):
    # Arrange
    game = senate_game
    senators = _senators(game)
    senators[0].influence = 35
    senators[0].save()
    execute_effects_and_manage_actions(game.id, resolver)
    senators[1].influence = 50
    senators[1].save()

    # Act
    execute_effects_and_manage_actions(game.id, resolver)

    # Assert
    senators[0].refresh_from_db()
    senators[1].refresh_from_db()
    assert senators[0].has_title(Senator.Title.CONSUL_FOR_LIFE)
    assert not senators[1].has_title(Senator.Title.CONSUL_FOR_LIFE)


@pytest.mark.django_db
def test_appointment_grants_no_influence_and_no_offices(
    senate_game: Game, resolver: FakeRandomResolver
):
    # Arrange
    game = senate_game
    senator = _senators(game)[1]
    senator.influence = 35
    senator.save()

    # Act
    execute_effects_and_manage_actions(game.id, resolver)

    # Assert
    senator.refresh_from_db()
    assert senator.influence == 35
    assert not senator.has_title(Senator.Title.PRESIDING_MAGISTRATE)
    assert not senator.has_title(Senator.Title.HRAO)


@pytest.mark.django_db
def test_election_does_not_override_appointment_made_in_the_same_turn(
    senate_game: Game, resolver: FakeRandomResolver
):
    # Arrange
    game = senate_game
    senators = _senators(game)
    appointee = senators[0]
    appointee.add_title(Senator.Title.CONSUL_FOR_LIFE)
    appointee.save()
    game.consul_for_life_appointed = True
    game.save()
    candidate = senators[1]
    create_test_motion(
        game,
        votes_yea=20,
        votes_nay=0,
        measure_type=Measure.Type.NOMINATE_CONSUL_FOR_LIFE,
        parameters={"senator": candidate.id},
    )
    for faction in game.factions.all():
        faction.add_status_item(FactionStatusItem.DONE)
        faction.save()

    # Act
    execute_effects_and_manage_actions(game.id, resolver)

    # Assert
    appointee.refresh_from_db()
    candidate.refresh_from_db()
    assert appointee.has_title(Senator.Title.CONSUL_FOR_LIFE)
    assert not candidate.has_title(Senator.Title.CONSUL_FOR_LIFE)
