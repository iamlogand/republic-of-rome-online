import pytest
from rorapp.classes.faction_status_item import FactionStatusItem
from rorapp.engine import recompute_state
from rorapp.models import AvailableAction, Faction, Game, Senator


@pytest.mark.django_db
def test_min_bid_is_higher_than_previous_highest_bid(basic_game: Game):
    # Arrange
    game = basic_game
    game.phase = Game.Phase.FORUM
    game.sub_phase = Game.SubPhase.INITIATIVE_AUCTION
    game.save()

    faction1: Faction = game.factions.get(position=1)
    faction2: Faction = game.factions.get(position=2)
    faction3: Faction = game.factions.get(position=3)

    faction3.set_bid_amount(1)
    faction3.save()

    faction1.set_bid_amount(2)
    faction1.save()

    faction2.add_status_item(FactionStatusItem.CURRENT_BIDDER)
    faction2.save()

    senator = Senator.objects.filter(game=game, faction=faction2).first()
    assert senator
    senator.talents = 5
    senator.save()

    # Act
    recompute_state(game.id)

    # Assert
    action = AvailableAction.objects.get(game=game, faction=faction2, base_name="Place bid")
    assert action.field_descriptors[0]["min"] == [3]
