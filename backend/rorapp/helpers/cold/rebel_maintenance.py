from typing import Iterable, List, Set

from rorapp.classes.faction_status_item import FactionStatusItem
from rorapp.models import Faction, Game, Legion, Senator


def filter_chargeable_rebel_legions(
    campaign_legions: Iterable[Legion], rebel_senator_ids: Set[int]
) -> List[Legion]:
    """Return legions requiring rebel maintenance, sorted by number.

    Veterans loyal to a rebel senator are exempt.
    """
    return sorted(
        [
            l
            for l in campaign_legions
            if not (l.veteran and l.allegiance_id in rebel_senator_ids)
        ],
        key=lambda l: l.number,
    )


def advance_to_redistribution(game: Game) -> None:
    game.sub_phase = Game.SubPhase.REDISTRIBUTION
    game.save()


def advance_to_hrao_disbandment_or_redistribution(game: Game) -> None:
    hrao = next(
        (
            s
            for s in Senator.objects.filter(game=game.id, alive=True)
            if s.has_title(Senator.Title.HRAO)
        ),
        None,
    )
    if hrao and hrao.faction_id:
        hrao_faction = Faction.objects.get(id=hrao.faction_id)
        hrao_faction.add_status_item(FactionStatusItem.AWAITING_DECISION)
        hrao_faction.save()
        game.sub_phase = Game.SubPhase.RELEASED_LEGIONS_DISBANDMENT
    else:
        game.sub_phase = Game.SubPhase.REDISTRIBUTION
    game.save()


