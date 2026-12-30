from typing import Callable, Optional, Sequence

import pytest
from rorapp.actions.declare_revolt import DeclareRevoltAction
from rorapp.actions.join_revolt import JoinRevoltAction
from rorapp.classes.faction_status_item import FactionStatusItem
from rorapp.classes.random_resolver import FakeRandomResolver
from rorapp.engine import tick
from rorapp.game_state.game_state_snapshot import GameStateSnapshot
from rorapp.models import Campaign, Fleet, Game, Legion, Senator, War


@pytest.fixture
def revolution_game(basic_game: Game) -> Game:
    game = basic_game
    game.phase = Game.Phase.REVOLUTION
    game.sub_phase = Game.SubPhase.START
    game.save()
    return game


@pytest.fixture
def declaration_game(revolution_game: Game) -> Game:
    game = revolution_game
    game.sub_phase = Game.SubPhase.PLAY_STATESMEN_CONCESSIONS
    game.save()
    for faction in game.factions.all():
        faction.add_status_item(FactionStatusItem.DONE)
        faction.save()
    return game


@pytest.fixture
def add_land_victor(
    declaration_game: Game,
) -> Callable[..., Campaign]:
    def add(
        family_name: str,
        legion_numbers: Sequence[int],
        fleet_numbers: Sequence[int] = (),
        master_of_horse_name: Optional[str] = None,
    ) -> Campaign:
        game = declaration_game
        commander = Senator.objects.get(game=game, family_name=family_name)
        commander.location = "Cisalpine Gaul"
        commander.save()

        master_of_horse = None
        if master_of_horse_name:
            master_of_horse = Senator.objects.get(
                game=game, family_name=master_of_horse_name
            )
            master_of_horse.add_title(Senator.Title.MASTER_OF_HORSE)
            master_of_horse.location = "Cisalpine Gaul"
            master_of_horse.save()

        war = War.objects.create(
            game=game,
            name=f"{family_name} War",
            index=0,
            land_strength=10,
            fleet_support=0,
            naval_strength=0,
            spoils=20,
            location="Cisalpine Gaul",
            status=War.Status.DEFEATED,
        )
        campaign = Campaign.objects.create(
            game=game,
            war=war,
            commander=commander,
            master_of_horse=master_of_horse,
        )
        for number in legion_numbers:
            Legion.objects.create(game=game, number=number, campaign=campaign)
        for number in fleet_numbers:
            Fleet.objects.create(game=game, number=number, campaign=campaign)
        return campaign

    return add


@pytest.fixture
def land_victor(add_land_victor: Callable[..., Campaign]) -> Campaign:
    return add_land_victor("Cornelius", [1, 2, 3, 4, 5])


@pytest.fixture
def civil_war_flag(settings) -> None:
    settings.FEATURE_FLAGS = {**settings.FEATURE_FLAGS, "civil_war": True}


@pytest.fixture
def declare_and_end_phase(
    resolver: FakeRandomResolver,
) -> Callable[[Campaign], None]:
    def declare(campaign: Campaign) -> None:
        commander = campaign.commander
        assert commander is not None and commander.faction_id is not None
        game_id = campaign.game_id
        tick(game_id, resolver)
        DeclareRevoltAction.execute(
            game_id, commander.faction_id, GameStateSnapshot(game_id), {}, resolver
        )
        tick(game_id, resolver)
        JoinRevoltAction.execute(
            game_id,
            commander.faction_id,
            GameStateSnapshot(game_id),
            {"Senators": []},
            resolver,
        )
        tick(game_id, resolver)

    return declare
