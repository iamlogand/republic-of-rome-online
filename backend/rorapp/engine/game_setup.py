import json
import os
from typing import List, Optional

from django.conf import settings
from django.db import transaction
from django.utils.timezone import now

from rorapp.classes.concession import Concession
from rorapp.classes.random_resolver import RandomResolver, RealRandomResolver
from rorapp.engine.tick import tick
from rorapp.helpers.hot.game_data import load_enemy_leaders, load_senators, load_statesmen
from rorapp.models import Faction, Game, Legion, Log, Senator, War


@transaction.atomic
def initialize_game(
    game: Game, random_resolver: Optional[RandomResolver] = None
) -> None:
    """Set up all initial game state: senators, deck, legions, wars, and
    kick off the first tick. Assumes validation (host, status, faction
    count) has already been performed by the caller."""

    random_resolver = random_resolver or RealRandomResolver()
    factions = Faction.objects.filter(game=game)

    # Load senators from JSON data
    senators: List[Senator] = []
    senators_dict = load_senators()
    for senator_name, senator_data in senators_dict.items():
        if senator_data["scenario"] == 1:
            senator = Senator(
                family_name=senator_name,
                game=game,
                code=senator_data["code"],
                military=senator_data["military"],
                oratory=senator_data["oratory"],
                loyalty=senator_data["loyalty"],
                influence=senator_data["influence"],
            )
            senators.append(senator)

    # Select required number of senators
    senators = random_resolver.shuffle(senators)
    all_senators_shuffled = senators.copy()
    senators = senators[: len(factions) * 3]

    # Assign temporary rome consul
    rome_consul = senators[0]
    rome_consul.add_title(Senator.Title.ROME_CONSUL)
    rome_consul.add_title(Senator.Title.HRAO)
    rome_consul.influence += 5

    # Assign senators to factions
    senators = random_resolver.shuffle(senators)
    senator_iterator = iter(senators)
    for faction in factions:
        for _ in range(3):
            senator = next(senator_iterator)
            senator.faction = faction
            senator.save()

    # Build deck
    deck = []
    war_json_path = os.path.join(settings.BASE_DIR, "rorapp", "data", "war.json")
    with open(war_json_path, "r") as file:
        wars_dict = json.load(file)
    for key in wars_dict.keys():
        if key != "1st Punic War":
            deck.append("war:" + key)

    for concession in Concession:
        deck.append("concession:" + concession.value)

    for _ in range(7):
        deck.append("tribune")
    deck.append("assassin")
    deck.append("blackmail")
    deck.append("influence peddling")
    deck.append("secret bodyguard")
    deck.append("seduction")

    statesmen_dict = load_statesmen()
    for statesman_data in statesmen_dict.values():
        if statesman_data["scenario"] == 1:
            deck.append("statesman:" + statesman_data["code"])

    enemy_leaders_dict = load_enemy_leaders()
    for name in enemy_leaders_dict.keys():
        deck.append("leader:" + name)

    deck = random_resolver.shuffle_cards(deck)

    # Deal 3 faction cards to each faction
    # War and leader cards are skipped and shuffled back into the deck afterwards
    forum_discards = []
    for faction in factions:
        hand: list[str] = []
        while len(hand) < 3 and deck:
            card = deck.pop(0)
            if card.startswith("war:") or card.startswith("leader:"):
                forum_discards.append(card)
            else:
                hand.append(card)
        faction.cards = hand
        faction.save()
    deck.extend(forum_discards)
    for senator in all_senators_shuffled[len(factions) * 3 :]:
        deck.append("senator:" + str(senator.code))
    deck = random_resolver.shuffle_cards(deck)
    bottom = deck[-6:] + ["era ends"]
    bottom = random_resolver.shuffle_cards(bottom)
    deck = deck[:-6] + bottom

    game.deck = deck

    # Setup game
    game.step += 1
    game.started_on = now()
    game.phase = Game.Phase.INITIAL
    game.sub_phase = Game.SubPhase.FACTION_LEADER
    game.save()

    # Create legions
    for num in range(1, 5):
        Legion.objects.create(game=game, number=num, recently_raised=False)

    # Create 1st Punic War
    for key, value in wars_dict.items():
        if key == "1st Punic War":
            war = War(
                game=game,
                name=key,
                index=value["index"],
                land_strength=value["land_strength"],
                fleet_support=value["fleet_support"],
                naval_strength=value["naval_strength"],
                disaster_numbers=value["disaster_numbers"],
                standoff_numbers=value["standoff_numbers"],
                spoils=value["spoils"],
                famine=value["famine"],
                location=value["location"],
                status=War.Status.INACTIVE,
            )
            if "series_name" in value:
                war.series_name = value["series_name"]
            war.save()

    # Logging
    Log.create_object(
        game_id=game.id,
        text=f"The temporary Rome Consul is {rome_consul.display_name}.",
    )

    tick(game.id, random_resolver)
