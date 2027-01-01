from rorapp.helpers.hot.effective_loyalty import (
    get_effective_loyalty as _get_effective_loyalty,
)
from rorapp.models import Senator


def get_effective_loyalty(senator: Senator) -> int:
    return _get_effective_loyalty(
        senator, Senator.objects.filter(faction=senator.faction_id)
    )
