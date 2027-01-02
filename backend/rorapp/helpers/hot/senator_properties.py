from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from rorapp.models.senator import Senator


def get_display_name_with_faction(senator: "Senator") -> str:
    if senator.faction:
        return f"{senator.display_name} of {senator.faction.display_name}"
    return f"the Unaligned senator {senator.display_name}"
