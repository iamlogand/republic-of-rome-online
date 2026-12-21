from typing import Any, Dict, Optional, List
from rorapp.actions.meta.action_base import ActionBase
from rorapp.actions.meta.execution_result import ExecutionResult
from rorapp.classes.pending_decision_description import PendingDecisionDescription
from rorapp.classes.random_resolver import RandomResolver
from rorapp.game_state.game_state_live import GameStateLive
from rorapp.game_state.game_state_snapshot import GameStateSnapshot
from rorapp.helpers.active_motion import has_defeated_proposal
from rorapp.helpers.minimum_force import get_minimum_force_error, requires_force_consent
from rorapp.helpers.proposal_available import replacing_proconsul_proposal_available
from rorapp.helpers.senate_proposal import faction_can_propose, log_proposal, senate_open_for_proposals
from rorapp.models import (
    AvailableAction,
    Campaign,
    Faction,
    Game,
    Measure,
    Motion,
    Senator,
)


class ProposeReplacingProconsulAction(ActionBase):
    NAME = "Propose replacing proconsul"
    POSITION = 5

    def is_allowed(
        self, game_state: GameStateLive | GameStateSnapshot, faction_id: int
    ) -> Optional[Faction]:

        faction = game_state.get_faction(faction_id)
        if (
            faction
            and senate_open_for_proposals(game_state, Game.SubPhase.OTHER_BUSINESS)
            and faction_can_propose(game_state, faction)
            and replacing_proconsul_proposal_available(game_state)
        ):
            return faction
        return None

    def get_schema(
        self, snapshot: GameStateSnapshot, faction_id: int
    ) -> List[AvailableAction]:

        faction = self.is_allowed(snapshot, faction_id)
        if faction:
            proconsul_ids = [
                s.id for s in snapshot.senators if s.has_title(Senator.Title.PROCONSUL)
            ]
            replaceable_campaigns = sorted(
                [
                    c
                    for c in snapshot.campaigns
                    if not c.land_victory
                    and not c.rebel_army
                    and c.commander_id is not None
                    and c.commander_id in proconsul_ids
                    and not c.recently_deployed
                    and not c.recently_reinforced
                ],
                key=lambda c: c.id,
            )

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
                                }
                                for c in replaceable_campaigns
                            ],
                        },
                        {
                            "type": "select",
                            "name": "Replacement commander",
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

        # Retrieve and validate campaign
        campaign_id = int(selection["Campaign"])
        campaign = (
            Campaign.objects.select_related("commander", "war")
            .prefetch_related("legions", "fleets")
            .get(game=game, id=campaign_id)
        )

        # Check campaign has a commander
        if campaign.commander is None:
            return ExecutionResult(
                False, "Cannot replace commander of a campaign without a commander."
            )

        # Check campaign wasn't recently deployed
        if campaign.recently_deployed:
            return ExecutionResult(
                False,
                "Cannot replace commander of a campaign that was deployed this turn.",
            )

        # Check campaign wasn't recently reinforced
        if campaign.recently_reinforced:
            return ExecutionResult(
                False,
                "Cannot replace commander of a campaign that was reinforced this turn.",
            )

        # Retrieve and validate replacement commander
        replacement_commander_id = selection["Replacement commander"]
        replacement_commander = Senator.objects.get(
            game=game, id=replacement_commander_id
        )

        master_of_horse = next(
            (s for s in Senator.objects.filter(game=game, alive=True)
             if s.has_title(Senator.Title.MASTER_OF_HORSE)),
            None,
        )

        # Check replacement commander is available
        available_commanders = [
            s
            for s in Senator.objects.filter(
                game=game, alive=True, faction__isnull=False
            )
            if s.location == "Rome"
            and (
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

        if replacement_commander.id not in [c.id for c in available_commanders]:
            return ExecutionResult(False, "Invalid replacement commander selected.")

        is_dictator = replacement_commander.has_title(Senator.Title.DICTATOR)
        if is_dictator and master_of_horse is None:
            return ExecutionResult(False, "No Master of Horse available for the Dictator.")

        current_commander = campaign.commander
        war = campaign.war
        if campaign.land_victory or campaign.rebel_army:
            return ExecutionResult(False, "Invalid campaign selected.")

        land_force = sum(l.strength for l in campaign.legions.filter(destroyed=False))
        naval_force = campaign.fleets.filter(destroyed=False).count()

        error = get_minimum_force_error(war, land_force, naval_force)
        if error:
            return ExecutionResult(False, error)

        # Determine proposal
        if is_dictator and master_of_horse:
            proposal = f"Replace {current_commander.display_name} with {replacement_commander.display_name} and {master_of_horse.display_name} in the {war.name}"
        else:
            proposal = f"Replace {current_commander.display_name} with {replacement_commander.display_name} in the {war.name}"

        # Validate proposal
        if has_defeated_proposal(game, proposal):
            return ExecutionResult(False, "This proposal was previously rejected")

        # Create consent required status if below minimum force
        combined_military = replacement_commander.military + (master_of_horse.military if is_dictator and master_of_horse else 0)
        needs_consent = requires_force_consent(game.id, war, land_force, naval_force, combined_military)
        if needs_consent:
            replacement_commander.add_status_item(Senator.StatusItem.CONSENT_REQUIRED)
            replacement_commander.save()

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
            type=Measure.Type.REPLACE_PROCONSUL,
            position=0,
            parameters={
                "campaign": campaign.id,
                "new_commander": replacement_commander.id,
                "master_of_horse": master_of_horse.id if is_dictator and master_of_horse else None,
            },
        )

        motion.add_senator_role(replacement_commander.id, Motion.SenatorRole.NAMED_IN_PROPOSAL)
        replacement_commander.add_status_item(Senator.StatusItem.NAMED_IN_PROPOSAL)
        replacement_commander.save()
        if is_dictator and master_of_horse:
            motion.add_senator_role(master_of_horse.id, Motion.SenatorRole.NAMED_IN_PROPOSAL)
            master_of_horse.add_status_item(Senator.StatusItem.NAMED_IN_PROPOSAL)
            master_of_horse.save()
        if needs_consent:
            motion.add_senator_role(replacement_commander.id, Motion.SenatorRole.CONSENT_REQUIRED)
        motion.save(update_fields=["senator_roles"])

        consent_note = (
            f" {replacement_commander.display_name} must consent to the risky command."
            if needs_consent
            else ""
        )

        log_proposal(game_id, faction, game, note=consent_note)

        return ExecutionResult(True)
