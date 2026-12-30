from rorapp.helpers.hot.force_strength import force_strength
from rorapp.models import Campaign, War


def update_revolt_strength(revolt: War) -> None:
    rebel = revolt.primary_rebel
    assert rebel is not None
    army = Campaign.objects.select_related("master_of_horse").get(
        war=revolt, commander=rebel, dissolved=False
    )
    military = rebel.military
    if army.master_of_horse and army.master_of_horse.rebel:
        military += army.master_of_horse.military
    revolt.land_strength = force_strength(
        sum(l.strength for l in army.legions.filter(destroyed=False)), military
    )
    revolt.save(update_fields=["land_strength"])
