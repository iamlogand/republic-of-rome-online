from typing import Optional

from rorapp.models import Senator, War


def get_primary_rebel(game_id: int) -> Optional[Senator]:
    return (
        Senator.objects.filter(
            game=game_id,
            faction__isnull=False,
            revolts__status=War.Status.ACTIVE,
        )
        .select_related("faction")
        .first()
    )


def describe_rebel_outcome(rebel: Senator) -> str:
    assert rebel.faction is not None
    # His revolt stops being an Active War once he has won (1.11.3)
    active_wars = (
        War.objects.filter(game=rebel.game_id, status=War.Status.ACTIVE)
        .exclude(primary_rebel=rebel)
        .count()
    )
    # All players lose if 4 or more Active Wars remain (1.12.3)
    if active_wars < 4:
        return f", so {rebel.faction.display_name} wins."
    return (
        f", but with {active_wars} ongoing wars the Republic collapsed soon after."
    )
