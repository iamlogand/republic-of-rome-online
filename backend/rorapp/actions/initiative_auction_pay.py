from typing import Any, List, Dict, Optional
from rorapp.actions.meta.action_base import ActionBase
from rorapp.actions.meta.execution_result import ExecutionResult
from rorapp.classes.pending_decision_description import PendingDecisionDescription
from rorapp.classes.random_resolver import RandomResolver
from rorapp.classes.faction_status_item import FactionStatusItem
from rorapp.game_state.game_state_live import GameStateLive
from rorapp.game_state.game_state_snapshot import GameStateSnapshot
from rorapp.models import AvailableAction, Faction, Game, Log, Senator


class InitiativeAuctionPayAction(ActionBase):
    NAME = "Pay for initiative"
    POSITION = 1

    def is_allowed(
        self, game_state: GameStateLive | GameStateSnapshot, faction_id: int
    ) -> Optional[Faction]:

        faction = game_state.get_faction(faction_id)
        if (
            faction
            and game_state.game.phase == Game.Phase.FORUM
            and game_state.game.sub_phase == Game.SubPhase.INITIATIVE_AUCTION
            and faction.has_status_item(FactionStatusItem.AUCTION_WINNER)
        ):
            bid_amount = faction.get_bid_amount()
            if (
                bid_amount
                and len(
                    [
                        s
                        for s in game_state.senators
                        if s.faction
                        and s.faction.id == faction.id
                        and not s.captive
                        and s.location == "Rome"
                        and s.talents >= bid_amount
                    ]
                )
                > 1  # More than one senator can afford to pay, so the player must choose
            ):
                return faction
        return None

    def get_schema(
        self, snapshot: GameStateSnapshot, faction_id: int
    ) -> List[AvailableAction]:

        faction = self.is_allowed(snapshot, faction_id)
        if not faction:
            return []

        bid_amount = faction.get_bid_amount()
        if bid_amount is None:
            return []

        candidate_senators = sorted(
            [
                s
                for s in snapshot.senators
                if s.faction
                and s.faction.id == faction.id
                and s.alive
                and not s.captive
                and s.location == "Rome"
                and s.talents >= bid_amount
            ],
            key=lambda s: s.family_name,
        )

        if not candidate_senators:
            return []

        return [
            AvailableAction.objects.create(
                game=snapshot.game,
                faction=faction,
                base_name=self.NAME,
                position=self.POSITION,
                field_descriptors=[
                    {
                        "type": "select",
                        "name": "Payer",
                        "options": [
                            {
                                "value": s.id,
                                "object_class": "senator",
                                "id": s.id,
                            }
                            for s in candidate_senators
                        ],
                    },
                ],
                context={"talents": bid_amount},
            )
        ]

    def get_pending_decision(
        self, snapshot: GameStateSnapshot, faction_id: int
    ) -> Optional[str]:
        return PendingDecisionDescription.PAY_FOR_INITIATIVE

    def execute(
        self,
        game_id: int,
        faction_id: int,
        selection: Dict[str, Any],
        random_resolver: RandomResolver,
    ) -> ExecutionResult:
        senator_id = selection["Payer"]
        senator = Senator.objects.get(game=game_id, faction=faction_id, id=senator_id)
        faction = Faction.objects.get(game=game_id, id=faction_id)

        bid_amount = faction.get_bid_amount()
        if bid_amount is None or bid_amount > senator.talents or senator.captive:
            return ExecutionResult(False)

        senator.talents -= bid_amount
        senator.save()

        faction.remove_status_item(FactionStatusItem.AUCTION_WINNER)
        faction.set_bid_amount(None)

        game = Game.objects.get(id=game_id)
        game.sub_phase = Game.SubPhase.INITIATIVE_ROLL
        game.save()

        factions = Faction.objects.filter(game=game_id)
        for initiative_index in Faction.INITIATIVE_INDICES:
            if not any(f.has_initiative(initiative_index) for f in factions):
                faction.add_initiative(initiative_index)
                faction.add_status_item(FactionStatusItem.CURRENT_INITIATIVE)
                faction.save()

                Log.create_object(
                    game_id=game_id,
                    text=f"{senator.display_name} paid {bid_amount}T for initiative {initiative_index}.",
                )

                # Clean up
                for f in Faction.objects.filter(game=game_id):
                    f.set_bid_amount(None)
                    if f.has_status_item(FactionStatusItem.SKIPPED):
                        f.remove_status_item(FactionStatusItem.SKIPPED)
                    f.save()
                return ExecutionResult(True)

        return ExecutionResult(False)
