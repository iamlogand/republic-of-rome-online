from typing import List

from rorapp.game_state.game_state_snapshot import GameStateSnapshot
from rorapp.models import Campaign, Legion


def legions_to_sway(
    game_state: GameStateSnapshot, campaign: Campaign
) -> List[Legion]:
    """Legions that must roll to follow their commander into revolt (1.11.31)."""

    return sorted(
        (
            l
            for l in game_state.legions
            if l.campaign_id == campaign.id
            and not (l.veteran and l.allegiance_id == campaign.commander_id)
        ),
        key=lambda l: l.number,
    )
