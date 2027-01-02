from rorapp.helpers.cold.declare_revolt import REVOLT_LOCATION
from rorapp.helpers.cold.hrao import set_hrao
from rorapp.helpers.cold.unit_lists import unit_list_to_string
from rorapp.models import Campaign, Fleet, Log, Senator


def march_on_rome(campaign: Campaign) -> None:
    """Send the Primary Rebel on Rome once nobody can displace him (1.11.3)."""

    game_id = campaign.game_id
    commander = campaign.commander
    if not commander:
        return

    commander.location = REVOLT_LOCATION
    commander.save()

    # Fleets play no role in a revolt (1.11.3)
    fleets = list(Fleet.objects.filter(campaign=campaign, destroyed=False).order_by("number"))
    for fleet in fleets:
        fleet.campaign = None
    Fleet.objects.bulk_update(fleets, ["campaign"])

    # A loyal Master of Horse returns to Rome (1.11.32)
    master_of_horse = campaign.master_of_horse
    if master_of_horse and master_of_horse.rebel:
        master_of_horse = None
    if master_of_horse:
        master_of_horse.location = "Rome"
        master_of_horse.save()
        campaign.master_of_horse = None
        campaign.save()

    log_text = f"{commander.display_name} marched on Rome."
    if master_of_horse:
        log_text += f" {master_of_horse.display_name} returned to Rome."
    if fleets:
        log_text += (
            f" {unit_list_to_string([], fleets)} played no part in the revolt and "
            "returned to the reserve forces."
        )
    Log.create_object(game_id, log_text)

    if master_of_horse:
        # The returning Master of Horse may outrank the HRAO (1.09.11)
        set_hrao(game_id)
