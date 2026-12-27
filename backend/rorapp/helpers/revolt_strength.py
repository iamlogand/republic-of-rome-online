from rorapp.helpers.force_strength import force_strength
from rorapp.models import Legion, War


def update_revolt_strength(revolt: War) -> None:
    rebel = revolt.primary_rebel
    assert rebel is not None
    legions = Legion.objects.filter(campaign__war=revolt, campaign__commander=rebel)
    revolt.land_strength = force_strength(
        sum(l.strength for l in legions), rebel.military
    )
    revolt.save(update_fields=["land_strength"])
