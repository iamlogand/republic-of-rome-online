from typing import Any, Dict, Optional, List
from rorapp.actions.meta.action_base import ActionBase
from rorapp.actions.meta.execution_result import ExecutionResult
from rorapp.classes.pending_decision_description import PendingDecisionDescription
from rorapp.classes.random_resolver import RandomResolver
from rorapp.game_state.game_state_live import GameStateLive
from rorapp.game_state.game_state_snapshot import GameStateSnapshot
from rorapp.helpers.active_motion import has_defeated_proposal
from rorapp.helpers.minimum_force import get_minimum_force_error, requires_force_consent
from rorapp.helpers.proposal_available import deploying_forces_proposal_available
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
    War,
)
from rorapp.helpers.unit_lists import unit_list_to_string


class ProposeDeployingForcesAction(ActionBase):
    NAME = "Propose deploying forces"
    POSITION = 3

    def is_allowed(
        self, game_state: GameStateLive | GameStateSnapshot, faction_id: int
    ) -> Optional[Faction]:

        faction = game_state.get_faction(faction_id)
        if (
            faction
            and senate_open_for_proposals(game_state, Game.SubPhase.OTHER_BUSINESS)
            and faction_can_propose(game_state, faction)
            and deploying_forces_proposal_available(game_state)
        ):
            return faction
        return None

    def get_schema(
        self, snapshot: GameStateSnapshot, faction_id: int
    ) -> List[AvailableAction]:

        faction = self.is_allowed(snapshot, faction_id)
        if faction:
            master_of_horse_exists = any(
                s for s in snapshot.senators if s.has_title(Senator.Title.MASTER_OF_HORSE)
            )
            available_commanders = sorted(
                [
                    s
                    for s in snapshot.senators
                    if s.faction
                    and s.alive
                    and s.location == "Rome"
                    and (
                        s.has_title(Senator.Title.ROME_CONSUL)
                        or s.has_title(Senator.Title.FIELD_CONSUL)
                        or (s.has_title(Senator.Title.DICTATOR) and master_of_horse_exists)
                    )
                ],
                key=lambda s: s.family_name,
            )

            # Rome Consul can only be deployed if field consul has already been deployed
            # (Dictator has no such restriction)
            field_consuls = [
                s
                for s in available_commanders
                if s.has_title(Senator.Title.FIELD_CONSUL)
            ]
            field_consul = field_consuls[0] if len(field_consuls) == 1 else None
            if field_consul and field_consul.location == "Rome":
                available_commanders = [
                    s
                    for s in available_commanders
                    if not s.has_title(Senator.Title.ROME_CONSUL)
                ]

            available_legions = sorted(
                [l for l in snapshot.legions if l.campaign_id is None],
                key=lambda l: l.number,
            )
            available_fleets = sorted(
                [f for f in snapshot.fleets if f.campaign_id is None],
                key=lambda f: f.number,
            )

            target_wars = sorted(snapshot.wars, key=lambda w: w.id)

            return [
                AvailableAction.objects.create(
                    game=snapshot.game,
                    faction=faction,
                    base_name=self.NAME,
                    position=self.POSITION,
                    field_descriptors=[
                        {
                            "type": "select",
                            "name": "Commander",
                            "group_by": "faction",
                            "options": [
                                {
                                    "value": s.id,
                                    "object_class": "senator",
                                    "id": s.id,
                                }
                                for s in available_commanders
                            ],
                        },
                        {
                            "type": "select",
                            "name": "Target war",
                            "options": [
                                {
                                    "value": w.id,
                                    "object_class": "war",
                                    "id": w.id,
                                }
                                for w in target_wars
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
                                }
                                for l in available_legions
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
                                }
                                for f in available_fleets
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

        # Retrieve and validate selection
        commander_id = selection["Commander"]
        commander = Senator.objects.get(game=game, id=commander_id)
        all_senators = list(Senator.objects.filter(game=game, alive=True, faction__isnull=False))
        master_of_horse = next(
            (s for s in all_senators if s.has_title(Senator.Title.MASTER_OF_HORSE)),
            None,
        )
        available_commanders = [
            s
            for s in all_senators
            if (
                s.has_title(Senator.Title.ROME_CONSUL)
                or s.has_title(Senator.Title.FIELD_CONSUL)
                or (s.has_title(Senator.Title.DICTATOR) and master_of_horse is not None)
            )
        ]

        # Rome Consul can only be deployed if field consul has already been deployed
        # (Dictator has no such restriction)
        field_consuls = [
            s for s in available_commanders if s.has_title(Senator.Title.FIELD_CONSUL)
        ]
        field_consul = field_consuls[0] if len(field_consuls) == 1 else None
        if field_consul and field_consul.location == "Rome":
            available_commanders = [
                s
                for s in available_commanders
                if not s.has_title(Senator.Title.ROME_CONSUL)
            ]

        # Check if selected commander is available
        if commander.id not in [c.id for c in available_commanders]:
            return ExecutionResult(False, "Invalid commander selected.")

        is_dictator = commander.has_title(Senator.Title.DICTATOR)
        if is_dictator and master_of_horse is None:
            return ExecutionResult(False, "No Master of Horse available for the Dictator.")

        war_id = selection["Target war"]
        war = War.objects.get(game=game, id=war_id)

        if commander.location != "Rome":
            return ExecutionResult(False, "Commander is not available for deployment.")

        # Identify existing campaign that will merge with this one
        try:
            existing_campaign = Campaign.objects.get(
                game=game_id, war=war, dissolved=False, commander=None
            )
        except Campaign.DoesNotExist:
            existing_campaign = None

        legion_ids = selection["Legions"] if "Legions" in selection else []
        legions = Legion.objects.filter(game=game, id__in=legion_ids).order_by("number")
        if len(legion_ids) != len(legions):
            return ExecutionResult(False, "Invalid legions selected.")

        fleet_ids = selection["Fleets"] if "Fleets" in selection else []
        fleets = Fleet.objects.filter(game=game, id__in=fleet_ids).order_by("number")
        if len(fleet_ids) != len(fleets):
            return ExecutionResult(False, "Invalid fleets selected.")

        if not legions and not fleets:
            return ExecutionResult(False, "No legions or fleets selected.")

        land_force = sum(l.strength for l in legions)
        if existing_campaign:
            land_force += sum(l.strength for l in existing_campaign.legions.filter(destroyed=False))
        naval_force = len(fleets)
        if existing_campaign:
            naval_force += existing_campaign.fleets.filter(destroyed=False).count()

        # Check deployed force won't be automatically recalled when senate closes
        error = get_minimum_force_error(war, land_force, naval_force)
        if error:
            return ExecutionResult(False, error)

        # Determine proposal
        proposal = f"Deploy {commander.display_name}"
        if is_dictator and master_of_horse:
            proposal += f" and {master_of_horse.display_name}"
        if legions or fleets:
            proposal += " with command of"
        proposal += f" {unit_list_to_string(list(legions), list(fleets))}"
        proposal += f" to the {war.name}"

        # Validate proposal
        if has_defeated_proposal(game, proposal):
            return ExecutionResult(False, "This proposal was previously rejected")

        # Create consent required status if below minimum force
        combined_military = commander.military + (master_of_horse.military if is_dictator and master_of_horse else 0)
        needs_consent = requires_force_consent(game.id, war, land_force, naval_force, combined_military)
        if needs_consent:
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
            type=Measure.Type.DEPLOY_FORCES,
            position=0,
            parameters={
                "commander": commander.id,
                "master_of_horse": master_of_horse.id if is_dictator and master_of_horse else None,
                "legion_ids": [l.id for l in legions],
                "fleet_ids": [f.id for f in fleets],
                "war": war.id,
            },
        )

        motion.add_senator_role(commander.id, Motion.SenatorRole.NAMED_IN_PROPOSAL)
        commander.add_status_item(Senator.StatusItem.NAMED_IN_PROPOSAL)
        commander.save()
        if is_dictator and master_of_horse:
            motion.add_senator_role(master_of_horse.id, Motion.SenatorRole.NAMED_IN_PROPOSAL)
            master_of_horse.add_status_item(Senator.StatusItem.NAMED_IN_PROPOSAL)
            master_of_horse.save()
        if needs_consent:
            motion.add_senator_role(commander.id, Motion.SenatorRole.CONSENT_REQUIRED)
        motion.save(update_fields=["senator_roles"])

        consent_note = (
            f" {commander.display_name} must consent to the risky command."
            if needs_consent
            else ""
        )

        log_proposal(game_id, faction, game, note=consent_note)

        return ExecutionResult(True)
