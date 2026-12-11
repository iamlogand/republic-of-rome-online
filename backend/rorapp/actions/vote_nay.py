from typing import Any, Dict, Optional, List
from rorapp.actions.meta.action_base import ActionBase
from rorapp.actions.meta.execution_result import ExecutionResult
from rorapp.classes.pending_decision_description import PendingDecisionDescription
from rorapp.classes.random_resolver import RandomResolver
from rorapp.classes.faction_status_item import FactionStatusItem
from rorapp.game_state.game_state_live import GameStateLive
from rorapp.game_state.game_state_snapshot import GameStateSnapshot
from rorapp.helpers.consul_for_life import (
    consul_for_life_vote_bonus,
    consul_for_life_vote_bonus_message,
)
from rorapp.helpers.proposal_parsing import get_land_bill_repeal_sponsor
from rorapp.helpers.game_data import load_land_bills
from rorapp.helpers.senate_voting import faction_senators_attending_senate
from rorapp.helpers.text import format_list, pluralize
from rorapp.models import AvailableAction, Faction, Game, Senator, Log

_LAND_BILLS = load_land_bills()


class VoteNayAction(ActionBase):
    NAME = "Vote nay"
    POSITION = 2

    def is_allowed(
        self, game_state: GameStateLive | GameStateSnapshot, faction_id: int
    ) -> Optional[Faction]:

        faction = game_state.get_faction(faction_id)
        if (
            faction
            and game_state.game.phase == Game.Phase.SENATE
            and game_state.game.sub_phase != Game.SubPhase.ASSASSINATION_RESOLUTION
            and not (
                game_state.game.current_proposal is None
                or game_state.game.current_proposal == ""
            )
            and not any(
                s
                for s in game_state.senators
                if s.has_status_item(Senator.StatusItem.CONSENT_REQUIRED)
            )
            and (
                faction.has_status_item(FactionStatusItem.CALLED_TO_VOTE)
                or (
                    any(
                        s
                        for s in game_state.senators
                        if s.faction
                        and s.faction.id == faction.id
                        and s.has_title(Senator.Title.PRESIDING_MAGISTRATE)
                    )
                    and not faction.has_status_item(FactionStatusItem.DONE)
                    and not any(
                        f
                        for f in game_state.factions
                        if f.has_status_item(FactionStatusItem.CALLED_TO_VOTE)
                    )
                )
            )
        ):
            sponsor = get_land_bill_repeal_sponsor(
                game_state.game.current_proposal, game_state.senators
            )
            if sponsor and sponsor.faction_id == faction.id:
                return None
            return faction
        return None

    def get_schema(
        self, snapshot: GameStateSnapshot, faction_id: int
    ) -> List[AvailableAction]:

        faction = self.is_allowed(snapshot, faction_id)
        if faction:
            return [
                AvailableAction.objects.create(
                    game=snapshot.game,
                    faction=faction,
                    base_name=self.NAME,
                    position=self.POSITION,
                    field_descriptors=[],
                )
            ]
        return []

    def get_pending_decision(
        self, snapshot: GameStateSnapshot, faction_id: int
    ) -> Optional[str]:
        return PendingDecisionDescription.CAST_VOTE

    def execute(
        self,
        game_id: int,
        faction_id: int,
        selection: Dict[str, Any],
        random_resolver: RandomResolver,
    ) -> ExecutionResult:

        faction = Faction.objects.get(game=game_id, id=faction_id)
        faction.remove_status_item(FactionStatusItem.CALLED_TO_VOTE)
        faction.add_status_item(FactionStatusItem.DONE)
        faction.save()

        game = Game.objects.get(id=game_id)

        land_bill_against_pop = None
        if game.current_proposal and game.current_proposal.startswith("Pass type "):
            bill_type = game.current_proposal[len("Pass type "):].split(" ")[0]
            land_bill_against_pop = _LAND_BILLS[bill_type]["pass_against_popularity"]

        senators = faction_senators_attending_senate(game_id, faction)
        vote_count = 0
        for senator in senators:
            senator.add_status_item(Senator.StatusItem.VOTED_NAY)
            vote_count += senator.votes + consul_for_life_vote_bonus(
                senator, game.current_proposal
            )
            if land_bill_against_pop is not None:
                senator.change_popularity(land_bill_against_pop)

        update_fields = ["status_items"]
        if land_bill_against_pop is not None:
            update_fields.append("popularity")
        Senator.objects.bulk_update(senators, update_fields)

        game.votes_nay += vote_count
        game.save()

        log_message = (
            f"Senators in {faction.display_name} voted nay with "
            f"{pluralize(vote_count, 'vote')}."
        )
        bonus_message = consul_for_life_vote_bonus_message(
            senators, game.current_proposal
        )
        if bonus_message:
            log_message += f" {bonus_message}"
        Log.create_object(game_id, log_message)

        if land_bill_against_pop is not None:
            names = format_list([s.display_name for s in senators])
            Log.create_object(
                game_id,
                f"{names} of {faction.display_name} lost {abs(land_bill_against_pop)} popularity for voting against the land bill.",
            )

        return ExecutionResult(True)
