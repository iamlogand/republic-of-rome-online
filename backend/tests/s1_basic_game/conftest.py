from typing import Callable, Sequence

import pytest
from rorapp.helpers.hot.force_strength import force_strength
from rorapp.models import Campaign, Game, Legion, Senator, War


@pytest.fixture
def land_campaign(basic_game: Game):
    game = basic_game
    game.phase = Game.Phase.COMBAT
    game.sub_phase = Game.SubPhase.START
    game.unrest = 3
    game.save()

    war = War.objects.create(
        game=game,
        name="1st Gallic War",
        series_name="Gallic",
        index=0,
        land_strength=10,
        fleet_support=0,
        naval_strength=0,
        disaster_numbers=[13],
        standoff_numbers=[15],
        spoils=20,
        location="Cisalpine Gaul",
        status=War.Status.ACTIVE,
    )

    commander = Senator.objects.get(game=game, family_name="Cornelius")
    commander.add_title(Senator.Title.FIELD_CONSUL)
    commander.location = war.location
    commander.save()

    return Campaign.objects.create(game=game, war=war, commander=commander)


@pytest.fixture
def naval_campaign(basic_game: Game):
    game = basic_game
    game.phase = Game.Phase.COMBAT
    game.sub_phase = Game.SubPhase.START
    game.unrest = 3
    game.save()

    war = War.objects.create(
        game=game,
        name="1st Punic War",
        series_name="Punic",
        index=0,
        land_strength=10,
        fleet_support=5,
        naval_strength=10,
        disaster_numbers=[13],
        standoff_numbers=[11, 14],
        spoils=35,
        location="Sicilia",
        status=War.Status.ACTIVE,
    )

    commander = Senator.objects.get(game=game, family_name="Cornelius")
    commander.add_title(Senator.Title.FIELD_CONSUL)
    commander.location = war.location
    commander.save()

    return Campaign.objects.create(game=game, war=war, commander=commander)


@pytest.fixture
def revolt_battle(basic_game: Game) -> Callable[..., Campaign]:
    """A Senate army facing the Primary Rebel in the Combat Phase."""

    def build(
        rebel_legions: Sequence[int],
        senate_legions: Sequence[int],
        other_senate_legions: Sequence[int] = (),
    ) -> Campaign:
        game = basic_game
        game.phase = Game.Phase.COMBAT
        game.unrest = 3
        game.save()

        rebel = Senator.objects.get(game=game, family_name="Cornelius")
        rebel.rebel = True
        rebel.location = "Italia"
        rebel.save()
        revolt = War.objects.create(
            game=game,
            name="Revolt",
            index=0,
            land_strength=force_strength(len(rebel_legions), rebel.military),
            fleet_support=0,
            naval_strength=0,
            spoils=0,
            location="Italia",
            status=War.Status.ACTIVE,
            primary_rebel=rebel,
        )
        rebel_army = Campaign.objects.create(game=game, war=revolt, commander=rebel)
        for number in rebel_legions:
            Legion.objects.create(game=game, number=number, campaign=rebel_army)

        armies = []
        for name, legions in [
            ("Manlius", senate_legions),
            ("Fabius", other_senate_legions),
        ]:
            if not legions:
                continue
            commander = Senator.objects.get(game=game, family_name=name)
            commander.location = "Italia"
            commander.add_title(Senator.Title.PROCONSUL)
            commander.save()
            army = Campaign.objects.create(game=game, war=revolt, commander=commander)
            for number in legions:
                Legion.objects.create(game=game, number=number, campaign=army)
            armies.append(army)
        return armies[0]

    return build
