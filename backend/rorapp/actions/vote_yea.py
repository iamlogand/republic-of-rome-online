from typing import Any, Dict, Optional, List
from rorapp.actions.meta.action_base import ActionBase
from rorapp.actions.meta.execution_result import ExecutionResult
from rorapp.classes.pending_decision_description import PendingDecisionDescription
from rorapp.classes.random_resolver import RandomResolver
from rorapp.classes.faction_status_item import FactionStatusItem
from rorapp.game_state.game_state_live import GameStateLive
from rorapp.game_state.game_state_snapshot import GameStateSnapshot
from rorapp.helpers.active_motion import get_voting_motion, has_active_proposal
from rorapp.helpers.consul_for_life import (
    consul_for_life_vote_bonus,
    consul_for_life_vote_bonus_message,
)
from rorapp.helpers.game_data import load_land_bills
from rorapp.helpers.senate_voting import faction_senators_attending_senate
from rorapp.helpers.submit_motion_helper import (
    auto_submit_pm_motion,
    has_pm_submittable_motion,
)
from rorapp.helpers.text import format_list, pluralize
from rorapp.models import AvailableAction, Faction, Game, Measure, Senator, Log

_LAND_BILLS = load_land_bills()


class VoteYeaAction(ActionBase):
    NAME = "Vote yea"
    POSITION = 1

    def is_allowed(
        self, game_state: GameStateLive | GameStateSnapshot, faction_id: int
    ) -> Optional[Faction]:

        faction = game_state.get_faction(faction_id)
        if not faction:
            return None
        if game_state.game.phase != Game.Phase.SENATE:
            return None
        if game_state.game.sub_phase == Game.SubPhase.ASSASSINATION_RESOLUTION:
            return None
        if any(
            s
            for s in game_state.senators
            if s.has_status_item(Senator.StatusItem.CONSENT_REQUIRED)
        ):
            return None

        has_proposal = has_active_proposal(game_state.game)
        is_pm = any(
            s
            for s in game_state.senators
            if s.faction
            and s.faction.id == faction.id
            and s.has_title(Senator.Title.PRESIDING_MAGISTRATE)
        )
        no_one_called = not any(
            f
            for f in game_state.factions
            if f.has_status_item(FactionStatusItem.CALLED_TO_VOTE)
        )

        # Called faction can vote on an active proposal
        if has_proposal and faction.has_status_item(FactionStatusItem.CALLED_TO_VOTE):
            return faction

        # PM can vote first on an active proposal
        if (
            has_proposal
            and is_pm
            and not faction.has_status_item(FactionStatusItem.DONE)
            and no_one_called
        ):
            return faction

        # PM can vote to auto-submit a ready motion
        if (
            not has_proposal
            and is_pm
            and not faction.has_status_item(FactionStatusItem.DONE)
            and no_one_called
            and has_pm_submittable_motion(game_state, faction_id)
        ):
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

        game = Game.objects.get(id=game_id)
        if not has_active_proposal(game):
            if not auto_submit_pm_motion(game_id, faction_id):
                return ExecutionResult(False, "No proposal on the floor")

        faction = Faction.objects.get(game=game_id, id=faction_id)
        faction.remove_status_item(FactionStatusItem.CALLED_TO_VOTE)
        faction.add_status_item(FactionStatusItem.DONE)
        faction.save()

        game = Game.objects.get(id=game_id)
        motion = get_voting_motion(game)

        land_bill_repeal_yea_pop = None
        if motion:
            repeal_measure = motion.measures.filter(type=Measure.Type.REPEAL_LAND_BILL).first()
            if repeal_measure:
                bill_type = str(repeal_measure.parameters.get("bill_type", ""))
                if bill_type:
                    land_bill_repeal_yea_pop = _LAND_BILLS[bill_type]["repeal_voting_for_popularity_loss"]

        is_consul_for_life_vote = motion is not None and motion.measures.filter(type=Measure.Type.NOMINATE_CONSUL_FOR_LIFE).exists()

        senators = faction_senators_attending_senate(game_id, faction)
        vote_count = 0
        for senator in senators:
            senator.add_status_item(Senator.StatusItem.VOTED_YEA)
            vote_count += senator.votes + consul_for_life_vote_bonus(
                senator, is_consul_for_life_vote
            )
            if land_bill_repeal_yea_pop is not None:
                senator.change_popularity(land_bill_repeal_yea_pop)

        update_fields = ["status_items"]
        if land_bill_repeal_yea_pop is not None:
            update_fields.append("popularity")
        Senator.objects.bulk_update(senators, update_fields)

        if motion:
            senator_vote_counts = {
                s.id: s.votes + consul_for_life_vote_bonus(s, is_consul_for_life_vote)
                for s in senators
            }
            motion.faction_vote_yea(faction.id, senator_vote_counts)
            motion.save(update_fields=["senator_votes", "faction_voting_states"])

        log_message = (
            f"Senators in {faction.display_name} voted yea with "
            f"{pluralize(vote_count, 'vote')}."
        )
        bonus_message = consul_for_life_vote_bonus_message(
            senators, is_consul_for_life_vote
        )
        if bonus_message:
            log_message += f" {bonus_message}"
        Log.create_object(game_id, log_message)

        if land_bill_repeal_yea_pop is not None:
            names = format_list([s.display_name for s in senators])
            Log.create_object(
                game_id,
                f"{names} of {faction.display_name} lost {abs(land_bill_repeal_yea_pop)} popularity for voting to repeal the land bill.",
            )

        return ExecutionResult(True)
