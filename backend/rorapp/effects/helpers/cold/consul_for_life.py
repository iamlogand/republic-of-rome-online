from typing import Optional

from rorapp.helpers.hot.consul_for_life import APPOINTMENT_INFLUENCE_REQUIRED, is_eligible
from rorapp.models import Game, Log, Senator


def grant_consul_for_life(game_id: int, senator_id: int, appointed: bool) -> None:
    # An appointment supersedes an election made in the same turn (1.09.822)
    previous_holders = Senator.objects.filter(
        game=game_id, titles__contains=[Senator.Title.CONSUL_FOR_LIFE.value]
    )
    for previous_holder in previous_holders:
        if previous_holder.id != senator_id:
            previous_holder.remove_title(Senator.Title.CONSUL_FOR_LIFE)
            previous_holder.save()

    senator = Senator.objects.get(id=senator_id)
    senator.add_title(Senator.Title.CONSUL_FOR_LIFE)
    senator.save()

    if appointed:
        game = Game.objects.get(id=game_id)
        game.consul_for_life_appointed = True
        game.save()

    if senator.faction:
        if appointed:
            text = (
                f"{senator.display_name} of {senator.faction.display_name} reached "
                f"{senator.influence} Influence and became Consul for Life."
            )
        else:
            text = (
                f"{senator.display_name} of {senator.faction.display_name} was "
                f"elected Consul for Life."
            )
        Log.create_object(game_id, text)


def get_consul_for_life_appointee(senators) -> Optional[Senator]:
    candidates = [
        s
        for s in senators
        if is_eligible(s) and s.influence >= APPOINTMENT_INFLUENCE_REQUIRED
    ]
    if not candidates:
        return None

    faction_influence: dict[int, int] = {}
    for senator in senators:
        if senator.alive and senator.faction and not senator.captive:
            faction_influence[senator.faction.id] = (
                faction_influence.get(senator.faction.id, 0) + senator.influence
            )

    return sorted(
        candidates,
        key=lambda s: (-s.influence, -faction_influence[s.faction.id], s.code),
    )[0]
