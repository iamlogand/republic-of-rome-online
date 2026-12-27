import pytest
from rorapp.classes.concession import Concession
from rorapp.classes.random_resolver import FakeRandomResolver
from rorapp.engine import tick
from rorapp.models import Game, Senator


@pytest.mark.django_db
def test_senator_death_releases_concessions(
    mortality_game: Game, resolver: FakeRandomResolver
):
    # Arrange
    game = mortality_game
    senator = Senator.objects.get(game=game, family_name="Cornelius")
    senator.add_concession(Concession.MINING)
    senator.add_concession(Concession.LATIUM_TAX_FARMER)
    senator.save()
    resolver.mortality_chits = [[senator.code]]

    # Act
    tick(game.id, resolver)

    # Assert
    game.refresh_from_db()
    assert "mining" in game.concessions
    assert "Latium tax farmer" in game.concessions
    senator.refresh_from_db()
    assert senator.concessions == []


@pytest.mark.django_db
def test_faction_leader_death_clears_status_items(
    mortality_game: Game, resolver: FakeRandomResolver
):
    # Arrange
    game = mortality_game
    senator = Senator.objects.get(game=game, family_name="Cornelius")
    senator.add_title(Senator.Title.FACTION_LEADER)
    senator.add_status_item(Senator.StatusItem.CONSENT_REQUIRED)
    senator.save()
    resolver.mortality_chits = [[senator.code]]

    # Act
    tick(game.id, resolver)

    # Assert
    senator.refresh_from_db()
    assert senator.status_items == []
