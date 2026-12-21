from typing import Any, Dict, Optional, List
from rorapp.actions.meta.action_base import ActionBase
from rorapp.actions.meta.execution_result import ExecutionResult
from rorapp.classes.pending_decision_description import PendingDecisionDescription
from rorapp.classes.random_resolver import RandomResolver
from rorapp.game_state.game_state_live import GameStateLive
from rorapp.game_state.game_state_snapshot import GameStateSnapshot
from rorapp.helpers.active_motion import has_defeated_proposal
from rorapp.helpers.minimum_force import requires_force_consent
from rorapp.helpers.proposal_available import recalling_forces_proposal_available
from rorapp.helpers.senate_proposal import faction_can_propose, log_proposal, senate_open_for_proposals
from rorapp.models import (
    AvailableAction,
    Campaign,
    Faction,
    Fleet,
    Game,
    Legion,
    Measure,
    Motion,
    Senator,
)
from rorapp.helpers.text import pluralize
from rorapp.helpers.unit_lists import unit_list_to_string


class ProposeRecallingForcesAction(ActionBase):
    NAME = "Propose recalling forces"
    POSITION = 6

    def is_allowed(
        self, game_state: GameStateLive | GameStateSnapshot, faction_id: int
    ) -> Optional[Faction]:

        faction = game_state.get_faction(faction_id)
        if (
            faction
            and senate_open_for_proposals(game_state, Game.SubPhase.OTHER_BUSINESS)
            and faction_can_propose(game_state, faction)
            and recalling_forces_proposal_available(game_state)
        ):
            return faction
        return None

    def get_schema(
        self, snapshot: GameStateSnapshot, faction_id: int
    ) -> List[AvailableAction]:

        faction = self.is_allowed(snapshot, faction_id)
        if faction:
            deployed_legions = sorted(
                [l for l in snapshot.legions if l.campaign_id is not None],
                key=lambda l: l.number,
            )
            deployed_fleets = sorted(
                [f for f in snapshot.fleets if f.campaign_id is not None],
                key=lambda f: f.number,
            )
            proconsul_ids = [
                s.id for s in snapshot.senators if s.has_title(Senator.Title.PROCONSUL)
            ]
            proconsul_campaigns = [
                c
                for c in snapshot.campaigns
                if not c.land_victory
                and not c.rebel_army
                and (c.commander_id is None or c.commander_id in proconsul_ids)
                and not c.recently_deployed
                and not c.recently_reinforced
            ]

            return [
                AvailableAction.objects.create(
                    game=snapshot.game,
                    faction=faction,
                    base_name=self.NAME,
                    position=self.POSITION,
                    field_descriptors=[
                        {
                            "type": "select",
                            "name": "Campaign",
                            "options": [
                                {
                                    "value": c.id,
                                    "object_class": "campaign",
                                    "id": c.id,
                                    "signals": {
                                        "campaign": c.id,
                                        "commander": c.commander_id,
                                    },
                                }
                                for c in proconsul_campaigns
                            ],
                        },
                        {
                            "type": "boolean",
                            "name": "Recall commander",
                            "conditions": [
                                {
                                    "value1": "signal:commander",
                                    "operation": "!=",
                                    "value2": None,
                                },
                            ],
                        },
                        {
                            "type": "multiselect",
                            "name": "Legions",
                            "options": [
                                {
                                    "value": l.id,
                                    "object_class": "legion",
                                    "id": l.id,
                                    "conditions": [
                                        {
                                            "value1": "signal:campaign",
                                            "operation": "==",
                                            "value2": l.campaign_id,
                                        },
                                    ],
                                }
                                for l in deployed_legions
                            ],
                        },
                        {
                            "type": "multiselect",
                            "name": "Fleets",
                            "options": [
                                {
                                    "value": f.id,
                                    "object_class": "fleet",
                                    "id": f.id,
                                    "conditions": [
                                        {
                                            "value1": "signal:campaign",
                                            "operation": "==",
                                            "value2": f.campaign_id,
                                        },
                                    ],
                                }
                                for f in deployed_fleets
                            ],
                            "inline": True,
                        },
                    ],
                )
            ]
        return []

    def get_pending_decision(
        self, snapshot: GameStateSnapshot, faction_id: int
    ) -> Optional[str]:
        return PendingDecisionDescription.RAISE_PROPOSAL

    def execute(
        self,
        game_id: int,
        faction_id: int,
        selection: Dict[str, Any],
        random_resolver: RandomResolver,
    ) -> ExecutionResult:

        game = Game.objects.get(id=game_id)
        faction = Faction.objects.get(game=game_id, id=faction_id)

        campaign_id = int(selection["Campaign"])
        campaign = (
            Campaign.objects.select_related("commander", "war")
            .prefetch_related("legions", "fleets")
            .get(game=game, id=campaign_id)
        )

        legion_ids = selection["Legions"] if "Legions" in selection else []
        legions = Legion.objects.filter(game=game, id__in=legion_ids).order_by("number")
        if len(legion_ids) != len(legions):
            return ExecutionResult(False, "Invalid legions selected.")

        fleet_ids = selection["Fleets"] if "Fleets" in selection else []
        fleets = Fleet.objects.filter(game=game, id__in=fleet_ids).order_by("number")
        if len(fleet_ids) != len(fleets):
            return ExecutionResult(False, "Invalid fleets selected.")

        # Check that all forces are in the same campaign
        mismatch = False
        for legion in legions:
            if legion.campaign_id != campaign_id:
                mismatch = True
        for fleet in fleets:
            if fleet.campaign_id != campaign_id:
                mismatch = True
        if mismatch:
            return ExecutionResult(
                False, "All recalled forces must be from the same campaign."
            )

        # Check that force hasn't recently been deployed or reinforced
        if campaign.recently_deployed or campaign.recently_reinforced:
            return ExecutionResult(
                False,
                "Forces that were deployed or reinforced this turn can't be recalled.",
            )

        recall_commander = (
            selection["Recall commander"] if "Recall commander" in selection else False
        )

        # Check that something is being recalled
        if not legions and not fleets and (
            not recall_commander
            or not campaign.commander
            or campaign.legions.filter(destroyed=False)
            or campaign.fleets.filter(destroyed=False)
        ):
            return ExecutionResult(False, "No legions or fleets selected.")

        # Check that all forces are recalled if the commander is being recalled
        if recall_commander and (
            len(legions) < len(campaign.legions.filter(destroyed=False))
            or len(fleets) < len(campaign.fleets.filter(destroyed=False))
        ):
            return ExecutionResult(
                False,
                "If the commander is recalled, all his forces must be recalled as well.",
            )

        commander = campaign.commander
        war = campaign.war
        if campaign.land_victory or campaign.rebel_army:
            return ExecutionResult(False, "Invalid campaign selected.")
        land_force = sum(l.strength for l in campaign.legions.filter(destroyed=False)) - sum(
            l.strength for l in legions
        )
        naval_force = len(campaign.fleets.filter(destroyed=False)) - len(fleets)

        # Check remaining force won't be automatically recalled when senate closes
        if commander and not recall_commander:
            if war.naval_strength == 0:
                if land_force == 0:
                    return ExecutionResult(
                        False,
                        "A minimum of 1 legion must remain for the land battle. Leave at least 1 legion or recall all forces.",
                    )
                if naval_force < war.fleet_support:
                    fleet_text = pluralize(war.fleet_support, "fleet")
                    return ExecutionResult(
                        False,
                        f"Insufficient fleet support: a minimum of {fleet_text} must remain to support the land battle.",
                    )
            elif naval_force == 0:
                return ExecutionResult(
                    False,
                    "A minimum of 1 fleet must remain for the naval battle. Leave at least 1 fleet or recall all forces.",
                )

        # Determine proposal
        proposal = "Recall"
        if commander and recall_commander:
            proposal += f" {commander.display_name}"
            if legions and fleets:
                proposal += ","
            elif legions or fleets:
                proposal += " and"
        if legions or fleets:
            proposal += f" {unit_list_to_string(list(legions), list(fleets))}"
        proposal += " from"
        if not campaign.commander:
            proposal += " the"
        proposal += f" {campaign.display_name} in the {war.name}"

        # Validate proposal
        if has_defeated_proposal(game, proposal):
            return ExecutionResult(False, "This proposal was previously rejected")

        # Create consent required status if below minimum force
        needs_consent = False
        if commander and not recall_commander:
            if requires_force_consent(game.id, war, land_force, naval_force, commander.military):
                needs_consent = True
                commander.add_status_item(Senator.StatusItem.CONSENT_REQUIRED)
                commander.save()

        # Create motion and measure
        motion = Motion.objects.create(
            game=game,
            status=Motion.Status.VOTING,
            turn=game.turn,
            owner=faction,
            vote_modifiers={},
        )
        Measure.objects.create(
            motion=motion,
            type=Measure.Type.RECALL_FORCES,
            position=0,
            parameters={
                "campaign": campaign.id,
                "recall_commander": recall_commander,
                "legion_ids": [l.id for l in legions],
                "fleet_ids": [f.id for f in fleets],
            },
        )

        if needs_consent and commander:
            motion.add_senator_role(commander.id, Motion.SenatorRole.CONSENT_REQUIRED)
            motion.save(update_fields=["senator_roles"])

        log_proposal(game_id, faction, game)

        return ExecutionResult(True)
