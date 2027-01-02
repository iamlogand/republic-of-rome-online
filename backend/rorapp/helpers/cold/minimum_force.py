from typing import Optional

from rorapp.models import War

MINIMUM_LEGION_REQUIRED = "A minimum of 1 Legion is required for the land battle."
MINIMUM_FLEET_REQUIRED = "A minimum of 1 Fleet is required for the naval battle."


def insufficient_fleet_support(fleet_count: int) -> str:
    fleets_text = f"{fleet_count} Fleet{'s are' if fleet_count > 1 else ' is'}"
    return f"Insufficient Fleet support: at least {fleets_text} required to support the land battle."


def get_minimum_force_error(
    war: War, land_force: int, naval_force: int
) -> Optional[str]:
    if war.naval_strength == 0:
        if land_force == 0:
            return MINIMUM_LEGION_REQUIRED
        if not war.has_required_fleets(naval_force):
            return insufficient_fleet_support(war.fleet_support)
    else:
        if naval_force == 0:
            return MINIMUM_FLEET_REQUIRED
    return None
