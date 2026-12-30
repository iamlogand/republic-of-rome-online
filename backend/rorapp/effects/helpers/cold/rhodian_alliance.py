from typing import List

from django.db.models import F

from rorapp.classes.game_effect_item import GameEffect
from rorapp.helpers.cold.unit_lists import unit_list_to_string
from rorapp.models import Fleet, Game, Log, War

# Increased Rhodian involvement brings the total to 12 fleets, not 20 (1.13.2)
RHODIAN_FLEETS = {1: 8, 2: 12}


def end_rhodian_alliance(game: Game) -> List[Fleet]:
    count = game.rhodian_fleets_owed
    fleets = sorted(
        Fleet.objects.filter(game=game, destroyed=False).order_by(
            F("campaign").asc(nulls_first=True), "number"
        )[:count],
        key=lambda fleet: fleet.number,
    )
    Fleet.objects.filter(id__in=[fleet.id for fleet in fleets]).update(destroyed=True)
    War.objects.filter(game=game, rhodian_alliance=True).update(rhodian_alliance=False)

    game.remove_effect(GameEffect.RHODIAN_ALLIANCE)
    game.rhodian_alliance_rejectable = False
    game.rhodian_fleets_owed = 0
    game.save()

    if fleets:
        Log.create_object(
            game.id,
            f"Rhodes recalled {unit_list_to_string([], fleets)}, ending the alliance.",
        )
    else:
        Log.create_object(game.id, "The Rhodian alliance ended.")
    return fleets
