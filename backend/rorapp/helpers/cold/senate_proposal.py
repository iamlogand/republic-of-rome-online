from typing import Optional

from rorapp.models import Senator


def get_presiding_magistrate(senators) -> Optional[Senator]:
    """Return the senator holding the Presiding Magistrate title, or None."""
    return next(
        (s for s in senators if s.has_title(Senator.Title.PRESIDING_MAGISTRATE)),
        None,
    )
