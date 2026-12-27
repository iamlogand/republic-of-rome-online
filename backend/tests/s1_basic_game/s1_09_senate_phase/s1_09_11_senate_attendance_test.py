from typing import List, Optional

import pytest
from rorapp.actions.attract_knight import AttractKnightAction
from rorapp.actions.initiative_auction_bid import InitiativeAuctionBidAction
from rorapp.classes.faction_status_item import FactionStatusItem
from rorapp.classes.random_resolver import FakeRandomResolver
from rorapp.game_state.game_state_snapshot import GameStateSnapshot
from rorapp.helpers.cold.active_motion import has_active_proposal
from rorapp.models import AvailableAction, Faction, Game, Senator
from rorapp.engine import execute_action


def _option_ids(
    available_actions: List[AvailableAction], field_name: str
) -> List[int]:
    ids: List[int] = []
    for available_action in available_actions:
        for field in available_action.field_descriptors:
            if field["name"] == field_name:
                ids.extend(option["id"] for option in field["options"])
    return ids


def _send_abroad(senator: Optional[Senator]) -> Senator:
    assert senator is not None
    senator.location = "Sicilia"
    senator.save()
    return senator


@pytest.mark.django_db
def test_senator_away_from_rome_may_not_be_elected_consul(
    basic_game: Game, resolver: FakeRandomResolver
):
    # Arrange
    game = basic_game
    game.phase = Game.Phase.SENATE
    game.sub_phase = Game.SubPhase.CONSULAR_ELECTION
    game.save()
    faction: Faction = game.factions.get(position=1)
    senators = list(Senator.objects.filter(game=game, alive=True))
    abroad = _send_abroad(senators[0])

    # Act
    result = execute_action(
        game.id,
        faction.id,
        "Nominate consuls",
        {"Consul 1": abroad.id, "Consul 2": senators[1].id},
        resolver,
    )

    # Assert
    assert not result.success
    game.refresh_from_db()
    assert not has_active_proposal(game)


@pytest.mark.django_db
def test_senator_away_from_rome_may_not_bid_for_an_initiative(basic_game: Game):
    # Arrange
    game = basic_game
    game.phase = Game.Phase.FORUM
    game.sub_phase = Game.SubPhase.INITIATIVE_AUCTION
    game.save()
    faction: Faction = game.factions.get(position=1)
    faction.add_status_item(FactionStatusItem.CURRENT_BIDDER)
    faction.save()
    for senator in faction.senators.all():
        senator.talents = 0
        senator.save()
    solvent = faction.senators.first()
    assert solvent is not None
    solvent.talents = 10
    solvent.save()

    # Act
    snapshot = GameStateSnapshot(game.id)
    allowed_from_rome = InitiativeAuctionBidAction.is_allowed(snapshot, faction.id)
    _send_abroad(solvent)
    allowed_from_abroad = InitiativeAuctionBidAction.is_allowed(
        GameStateSnapshot(game.id), faction.id
    )

    # Assert
    assert allowed_from_rome is not None
    assert allowed_from_abroad is None


@pytest.mark.django_db
def test_senator_away_from_rome_is_not_offered_a_knight(basic_game: Game):
    # Arrange
    game = basic_game
    game.phase = Game.Phase.FORUM
    game.sub_phase = Game.SubPhase.ATTRACT_KNIGHT
    game.save()
    faction: Faction = game.factions.get(position=1)
    faction.add_status_item(FactionStatusItem.CURRENT_INITIATIVE)
    faction.save()
    abroad = _send_abroad(faction.senators.first())

    # Act
    schema = AttractKnightAction.get_schema(GameStateSnapshot(game.id), faction)

    # Assert
    assert abroad.id not in _option_ids(schema, "Senator")
