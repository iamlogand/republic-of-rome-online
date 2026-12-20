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
from rorapp.models import AvailableAction, Faction, Game, Measure, Motion, Senator, Log

_LAND_BILLS = load_land_bills()


VALID_DECISIONS = {"yea", "nay", "abstain"}


class AdvancedVoteAction(ActionBase):
    NAME = "Advanced vote"
    POSITION = 4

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

        if has_proposal and faction.has_status_item(FactionStatusItem.CALLED_TO_VOTE):
            return faction

        if (
            has_proposal
            and is_pm
            and not faction.has_status_item(FactionStatusItem.DONE)
            and no_one_called
        ):
            return faction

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
        if not faction:
            return []

        return [
            AvailableAction.objects.create(
                game=snapshot.game,
                faction=faction,
                base_name=self.NAME,
                position=self.POSITION,
                field_descriptors=[],
            )
        ]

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

        game_check = Game.objects.get(id=game_id)
        if not has_active_proposal(game_check):
            if not auto_submit_pm_motion(game_id, faction_id):
                return ExecutionResult(False, "No proposal on the floor")

        senator_votes = selection.get("senator_votes")
        if not isinstance(senator_votes, dict):
            return ExecutionResult(False)

        faction = Faction.objects.get(game=game_id, id=faction_id)
        own_senators = faction_senators_attending_senate(game_id, faction)

        # Keys must exactly match faction's senator IDs
        valid_ids = {str(s.id) for s in own_senators}
        if set(senator_votes.keys()) != valid_ids:
            return ExecutionResult(False)

        # Validate all entries
        for senator in own_senators:
            entry = senator_votes.get(str(senator.id))
            if not isinstance(entry, dict):
                return ExecutionResult(False)

            decision = entry.get("decision")
            if decision not in VALID_DECISIONS:
                return ExecutionResult(False)

            try:
                bought_votes = int(entry.get("bought_votes", 0))
            except (ValueError, TypeError):
                return ExecutionResult(False)

            if bought_votes < 0:
                return ExecutionResult(False)

            if bought_votes > senator.talents:
                return ExecutionResult(False)

        game = Game.objects.get(id=game_id)
        motion = get_voting_motion(game)

        # §1.09.14: abstaining is not allowed during the passage or repeal of a
        # land bill
        is_land_bill = motion is not None and motion.measures.filter(
            type__in=[Measure.Type.PASS_LAND_BILL, Measure.Type.REPEAL_LAND_BILL]
        ).exists()
        if is_land_bill and any(
            senator_votes[str(s.id)]["decision"] == "abstain" for s in own_senators
        ):
            return ExecutionResult(
                False, "Abstaining is not allowed during a land bill vote."
            )

        # Apply changes
        faction.remove_status_item(FactionStatusItem.CALLED_TO_VOTE)
        faction.add_status_item(FactionStatusItem.DONE)
        faction.save()

        is_consul_for_life_vote = motion is not None and motion.measures.filter(type=Measure.Type.NOMINATE_CONSUL_FOR_LIFE).exists()

        yea_count = 0
        nay_count = 0
        total_bought = 0
        yea_senators: List[Senator] = []
        nay_senators: List[Senator] = []
        abstain_senators: List[Senator] = []
        yea_bought = 0
        nay_bought = 0

        for senator in own_senators:
            entry = senator_votes[str(senator.id)]
            decision = entry["decision"]
            bought_votes = int(entry["bought_votes"])
            effective_votes = (
                senator.votes
                + bought_votes
                + consul_for_life_vote_bonus(senator, is_consul_for_life_vote)
            )

            senator.talents -= bought_votes
            total_bought += bought_votes

            if decision == "yea":
                senator.add_status_item(Senator.StatusItem.VOTED_YEA)
                yea_count += effective_votes
                yea_senators.append(senator)
                yea_bought += bought_votes
            elif decision == "nay":
                senator.add_status_item(Senator.StatusItem.VOTED_NAY)
                nay_count += effective_votes
                nay_senators.append(senator)
                nay_bought += bought_votes
            else:
                senator.add_status_item(Senator.StatusItem.ABSTAINED)
                abstain_senators.append(senator)

        land_bill_against_pop = None
        if motion:
            pass_measure = motion.measures.filter(type=Measure.Type.PASS_LAND_BILL).first()
            if pass_measure:
                bill_type = str(pass_measure.parameters.get("bill_type", ""))
                if bill_type:
                    land_bill_against_pop = _LAND_BILLS[bill_type]["pass_against_popularity"]

        land_bill_repeal_yea_pop = None
        if motion:
            repeal_measure = motion.measures.filter(type=Measure.Type.REPEAL_LAND_BILL).first()
            if repeal_measure:
                bill_type = str(repeal_measure.parameters.get("bill_type", ""))
                if bill_type:
                    land_bill_repeal_yea_pop = _LAND_BILLS[bill_type]["repeal_voting_for_popularity_loss"]

        if land_bill_against_pop is not None:
            for senator in nay_senators:
                senator.change_popularity(land_bill_against_pop)
        if land_bill_repeal_yea_pop is not None:
            for senator in yea_senators:
                senator.change_popularity(land_bill_repeal_yea_pop)

        update_fields = ["status_items", "talents"]
        if land_bill_against_pop is not None or land_bill_repeal_yea_pop is not None:
            update_fields.append("popularity")
        Senator.objects.bulk_update(own_senators, update_fields)

        if motion:
            senator_decisions = {}
            for senator in own_senators:
                entry = senator_votes[str(senator.id)]
                decision = entry["decision"]
                bought = int(entry["bought_votes"])
                effective = (
                    senator.votes
                    + bought
                    + consul_for_life_vote_bonus(senator, is_consul_for_life_vote)
                )
                if decision == "yea":
                    senator_decisions[senator.id] = {
                        "choice": Motion.VoteChoice.YEA,
                        "count": effective,
                    }
                elif decision == "nay":
                    senator_decisions[senator.id] = {
                        "choice": Motion.VoteChoice.NAY,
                        "count": effective,
                    }
                else:
                    senator_decisions[senator.id] = {
                        "choice": Motion.VoteChoice.ABSTAIN,
                        "count": 0,
                    }
            motion.faction_advanced_vote(faction.id, senator_decisions)
            motion.save(update_fields=["senator_votes", "faction_voting_states"])

        decisions = {senator_votes[str(s.id)]["decision"] for s in own_senators}
        if decisions == {"yea"}:
            log_message = f"Senators in {faction.display_name} voted yea with {pluralize(yea_count, 'vote')}"
            if total_bought > 0:
                log_message += f", spending {total_bought}T to buy {'a vote' if total_bought == 1 else 'votes'}"
            log_message += "."
        elif decisions == {"nay"}:
            log_message = f"Senators in {faction.display_name} voted nay with {pluralize(nay_count, 'vote')}"
            if total_bought > 0:
                log_message += f", spending {total_bought}T to buy {'a vote' if total_bought == 1 else 'votes'}"
            log_message += "."
        elif decisions == {"abstain"}:
            log_message = f"Senators in {faction.display_name} abstained."
        else:
            log_message = f"Senators in {faction.display_name} split their vote."
            if yea_senators:
                part = f" {format_list([s.display_name for s in yea_senators])} voted yea with {pluralize(yea_count, 'vote')}"
                if yea_bought > 0:
                    part += f", spending {yea_bought}T to buy {'a vote' if yea_bought == 1 else 'votes'}"
                log_message += part + "."
            if nay_senators:
                part = f" {format_list([s.display_name for s in nay_senators])} voted nay with {pluralize(nay_count, 'vote')}"
                if nay_bought > 0:
                    part += f", spending {nay_bought}T to buy {'a vote' if nay_bought == 1 else 'votes'}"
                log_message += part + "."
            if abstain_senators:
                log_message += f" {format_list([s.display_name for s in abstain_senators])} abstained."

        bonus_message = consul_for_life_vote_bonus_message(
            yea_senators + nay_senators, is_consul_for_life_vote
        )
        if bonus_message:
            log_message += f" {bonus_message}"
        Log.create_object(game_id, log_message)

        if land_bill_against_pop is not None and nay_senators:
            names = format_list([s.display_name for s in nay_senators])
            Log.create_object(
                game_id,
                f"{names} of {faction.display_name} lost {abs(land_bill_against_pop)} popularity for voting against the land bill.",
            )

        if land_bill_repeal_yea_pop is not None and yea_senators:
            names = format_list([s.display_name for s in yea_senators])
            Log.create_object(
                game_id,
                f"{names} of {faction.display_name} lost {abs(land_bill_repeal_yea_pop)} popularity for voting to repeal the land bill.",
            )

        return ExecutionResult(True)
