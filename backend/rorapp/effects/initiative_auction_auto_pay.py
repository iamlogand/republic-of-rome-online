from typing import List
from rorapp.classes.random_resolver import RandomResolver
from rorapp.classes.faction_status_item import FactionStatusItem
from rorapp.effects.meta.base import EffectBase, EffectResult
from rorapp.helpers.hot.faction_senators import get_faction_senators
from rorapp.game_state.game_state_snapshot import GameStateSnapshot
from rorapp.models import Faction, Game, Log, Senator


class InitiativeAuctionAutoPayEffect(EffectBase):
    PRIORITY = 10

    """
    After the initiative auction has been won,
    if the winning faction has only one senator that can afford to pay,
    automatically get that senator to pay for the initiative.
    """

    @classmethod
    def validate(cls, game_state: GameStateSnapshot) -> bool:
        if (
            game_state.game.phase == Game.Phase.FORUM
            and game_state.game.sub_phase == Game.SubPhase.INITIATIVE_AUCTION
            and any(
                f.has_status_item(FactionStatusItem.AUCTION_WINNER)
                for f in game_state.factions
            )
        ):
            if not any(f.get_bid_amount() is not None for f in game_state.factions):
                # The bid amount is zero, so no decision is needed
                return True

            for faction in game_state.factions:
                if faction.has_status_item(FactionStatusItem.AUCTION_WINNER):
                    bid_amount = faction.get_bid_amount()
                    if (
                        bid_amount
                        and len(
                            [
                                s for s in get_faction_senators(game_state.senators, faction.id)
                                if s.talents >= bid_amount
                                and not s.captive
                                and s.location == "Rome"
                            ]
                        )
                        == 1
                    ):
                        # One senator can afford to pay, so no decision is needed
                        return True
        return False

    @classmethod
    def execute(
        cls, game_id: int, snapshot: GameStateSnapshot, random_resolver: RandomResolver
    ) -> EffectResult:

        factions = Faction.objects.filter(game=game_id)
        for faction in factions:
            if faction.has_status_item(FactionStatusItem.AUCTION_WINNER):
                bid_amount = faction.get_bid_amount()
                senator = None

                if bid_amount:
                    # Ensure that only one senator can afford to pay
                    senators_that_can_pay: List[Senator] = []
                    for s in Senator.objects.filter(
                        game=game_id,
                        faction=faction,
                        alive=True,
                        captor__isnull=True,
                        location="Rome",
                    ):
                        if s.talents >= bid_amount:
                            senators_that_can_pay.append(s)
                    if len(senators_that_can_pay) != 1:
                        return EffectResult(executed=False)
                    senator = senators_that_can_pay[0]

                    senator.talents -= bid_amount
                    senator.save()

                faction.remove_status_item(FactionStatusItem.AUCTION_WINNER)

                # Clean up
                for f in factions:
                    f.set_bid_amount(None)
                    if f.has_status_item(FactionStatusItem.SKIPPED):
                        f.remove_status_item(FactionStatusItem.SKIPPED)
                    f.save()

                game = Game.objects.get(id=game_id)
                game.sub_phase = Game.SubPhase.INITIATIVE_ROLL
                game.save()

                factions = Faction.objects.filter(game=game_id)
                for initiative_index in Faction.INITIATIVE_INDICES:
                    if not any(f.has_initiative(initiative_index) for f in factions):
                        faction.add_initiative(initiative_index)
                        faction.add_status_item(FactionStatusItem.CURRENT_INITIATIVE)
                        faction.save()

                        if senator and bid_amount:
                            Log.create_object(
                                game_id=game_id,
                                text=f"{senator.display_name} paid {bid_amount}T for initiative {initiative_index}.",
                            )
                        return EffectResult()

        return EffectResult(executed=False)
