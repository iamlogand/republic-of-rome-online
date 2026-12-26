from typing import Iterable, List, Set

from rorapp.classes.faction_status_item import FactionStatusItem
from rorapp.helpers.force_strength import force_strength
from rorapp.helpers.text import pluralize
from rorapp.helpers.unit_lists import unit_list_to_string
from rorapp.models import Campaign, Faction, Game, Legion, Log, Senator, War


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


def _advance_to_redistribution(game: Game) -> None:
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


def pay_rebel_maintenance(game_id: int, game: Game) -> None:
    """
    Pay rebel maintenance and advance to redistribution, or to legion
    release if the rebels can't afford to maintain some of their legions.
    """

    revolt = (
        War.objects.filter(game_id=game_id, primary_rebel__isnull=False)
        .exclude(status=War.Status.DEFEATED)
        .select_related("primary_rebel__faction")
        .first()
    )
    if revolt is None:
        _advance_to_redistribution(game)
        return

    primary_rebel = revolt.primary_rebel
    if primary_rebel is None:
        _advance_to_redistribution(game)
        return

    rebel_campaign = Campaign.objects.filter(
        game_id=game_id, dissolved=False, commander=primary_rebel
    ).first()
    if rebel_campaign is None:
        _advance_to_redistribution(game)
        return

    rebel_senator_ids = set(
        Senator.objects.filter(game_id=game_id, rebel=True).values_list("id", flat=True)
    )
    chargeable_legions = filter_chargeable_rebel_legions(
        Legion.objects.filter(campaign=rebel_campaign, destroyed=False), rebel_senator_ids
    )

    total_cost = len(chargeable_legions) * 2
    if total_cost == 0:
        _advance_to_redistribution(game)
        return

    faction = primary_rebel.faction
    secondary_rebels = list(
        Senator.objects.filter(game_id=game_id, rebel=True, alive=True)
        .exclude(id=primary_rebel.id)
        .order_by("-talents")
    )
    faction_balance = faction.treasury if faction else 0
    total_available = (
        primary_rebel.talents
        + sum(s.talents for s in secondary_rebels)
        + faction_balance
    )
    affordable_legions = min(total_available // 2, len(chargeable_legions))
    remaining_charge = affordable_legions * 2

    personal_payment = min(primary_rebel.talents, remaining_charge)
    primary_rebel.talents -= personal_payment
    primary_rebel.save()
    remaining_charge -= personal_payment

    if remaining_charge > 0 and secondary_rebels:
        # Charge secondary rebels proportionally to their wealth
        total_balance = sum(s.talents for s in secondary_rebels)
        if total_balance >= remaining_charge:
            floors = [
                (s.talents * remaining_charge) // total_balance
                for s in secondary_rebels
            ]
            remainders = [
                (s.talents * remaining_charge) % total_balance for s in secondary_rebels
            ]
            indices_by_largest_remainder = sorted(
                range(len(secondary_rebels)), key=lambda i: -remainders[i]
            )
            leftover = remaining_charge - sum(floors)
            for i in indices_by_largest_remainder[:leftover]:
                floors[i] += 1
        else:
            floors = [s.talents for s in secondary_rebels]
        for i, senator in enumerate(secondary_rebels):
            senator.talents -= floors[i]
            senator.save()
        remaining_charge -= sum(floors)

    if remaining_charge > 0 and faction:
        faction_payment = min(faction.treasury, remaining_charge)
        faction.treasury -= faction_payment
        faction.save()

    legions_to_release = len(chargeable_legions) - affordable_legions
    amount_paid = total_cost - legions_to_release * 2

    if legions_to_release == 0:
        Log.create_object(
            game_id,
            f"The rebels spent {total_cost}T maintaining {pluralize(len(chargeable_legions), 'legion')}.",
        )
        _advance_to_redistribution(game)

    elif legions_to_release >= len(chargeable_legions):
        for legion in chargeable_legions:
            legion.campaign = None
            legion.released_by_rebel = True
        Legion.objects.bulk_update(
            chargeable_legions, ["campaign", "released_by_rebel"]
        )
        revolt.land_strength = force_strength(
            sum(l.strength for l in rebel_campaign.legions.filter(destroyed=False)),
            primary_rebel.military,
        )
        revolt.save()
        Log.create_object(
            game_id,
            f"The rebels couldn't afford to maintain any of their legions."
            f" {unit_list_to_string(chargeable_legions, [])} returned to the reserve forces.",
        )
        advance_to_hrao_disbandment_or_redistribution(game)

    else:
        maintained_count = len(chargeable_legions) - legions_to_release
        Log.create_object(
            game_id,
            f"The rebels spent {amount_paid}T maintaining {pluralize(maintained_count, 'legion')},"
            f" but couldn't afford to maintain the rest."
            f" They must release {pluralize(legions_to_release, 'legion')}.",
        )
        game.rebel_legions_to_release = legions_to_release
        game.sub_phase = Game.SubPhase.REBEL_LEGIONS_RELEASE
        game.save()
        if primary_rebel.faction_id:
            faction = Faction.objects.get(id=primary_rebel.faction_id)
            faction.add_status_item(FactionStatusItem.AWAITING_DECISION)
            faction.save()
