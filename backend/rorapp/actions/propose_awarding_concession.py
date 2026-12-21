from typing import Any, Dict, Optional, List
from rorapp.actions.meta.action_base import ActionBase
from rorapp.actions.meta.execution_result import ExecutionResult
from rorapp.classes.concession import Concession
from rorapp.classes.pending_decision_description import PendingDecisionDescription
from rorapp.classes.random_resolver import RandomResolver
from rorapp.game_state.game_state_live import GameStateLive
from rorapp.game_state.game_state_snapshot import GameStateSnapshot
from rorapp.helpers.proposal_available import awarding_concession_proposal_available
from rorapp.helpers.senate_proposal import faction_can_propose, log_proposal, senate_open_for_proposals
from rorapp.models import AvailableAction, Faction, Game, Measure, Motion, Senator


class ProposeAwardingConcessionAction(ActionBase):
    NAME = "Propose awarding concession"
    POSITION = 0

    def is_allowed(
        self, game_state: GameStateLive | GameStateSnapshot, faction_id: int
    ) -> Optional[Faction]:

        faction = game_state.get_faction(faction_id)
        if (
            faction
            and senate_open_for_proposals(game_state, Game.SubPhase.OTHER_BUSINESS)
            and faction_can_propose(game_state, faction)
            and awarding_concession_proposal_available(game_state)
        ):
            return faction
        return None

    def get_schema(
        self, snapshot: GameStateSnapshot, faction_id: int
    ) -> List[AvailableAction]:

        faction = self.is_allowed(snapshot, faction_id)
        if faction:
            senators = sorted(
                [
                    s
                    for s in snapshot.senators
                    if s.faction and s.alive and s.location == "Rome"
                ],
                key=lambda s: s.family_name,
            )

            return [
                AvailableAction.objects.create(
                    game=snapshot.game,
                    faction=faction,
                    base_name=self.NAME,
                    position=self.POSITION,
                    field_descriptors=[
                        {
                            "type": "select",
                            "name": "Concession",
                            "options": [
                                {
                                    "value": c,
                                    "name": c,
                                }
                                for c in snapshot.game.available_concessions
                            ],
                        },
                        {
                            "type": "select",
                            "name": "Senator",
                            "group_by": "faction",
                            "options": [
                                {
                                    "value": s.id,
                                    "object_class": "senator",
                                    "id": s.id,
                                }
                                for s in senators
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

        # Parse concession
        concession_value = selection["Concession"]
        try:
            concession = Concession(concession_value)
        except ValueError:
            return ExecutionResult(False, "Invalid concession.")

        if concession_value not in game.available_concessions:
            return ExecutionResult(False, "Concession is not available.")

        # Get senator
        senator = Senator.objects.get(
            game=game_id, id=selection["Senator"], alive=True
        )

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
            type=Measure.Type.AWARD_CONCESSION,
            position=0,
            parameters={"concession": concession.value, "senator": senator.id},
        )

        motion.add_senator_role(senator.id, Motion.SenatorRole.NAMED_IN_PROPOSAL)
        motion.save(update_fields=["senator_roles"])
        senator.add_status_item(Senator.StatusItem.NAMED_IN_PROPOSAL)
        senator.save()

        log_proposal(game_id, faction, game)

        return ExecutionResult(True)
