from typing import Any, Dict, Optional, List
from rorapp.actions.meta.action_base import ActionBase
from rorapp.actions.meta.execution_result import ExecutionResult
from rorapp.classes.pending_decision_description import PendingDecisionDescription
from rorapp.classes.random_resolver import RandomResolver
from rorapp.classes.faction_status_item import FactionStatusItem
from rorapp.game_state.game_state_live import GameStateLive
from rorapp.game_state.game_state_snapshot import GameStateSnapshot
from rorapp.helpers.active_motion import get_defeated_proposals
from rorapp.helpers.censor_candidates import get_eligible_censor_candidates
from rorapp.helpers.proposal_available import censor_election_proposal_available
from rorapp.helpers.senate_proposal import log_proposal, senate_open_for_proposals
from rorapp.models import AvailableAction, Faction, Game, Measure, Motion, Senator


class NominateCensorAction(ActionBase):
    NAME = "Nominate Censor"
    POSITION = 0

    def is_allowed(
        self, game_state: GameStateLive | GameStateSnapshot, faction_id: int
    ) -> Optional[Faction]:

        faction = game_state.get_faction(faction_id)
        if (
            faction
            and senate_open_for_proposals(game_state, Game.SubPhase.CENSOR_ELECTION)
            and not any(
                s
                for s in game_state.senators
                if s.has_status_item(Senator.StatusItem.UNANIMOUSLY_DEFEATED)
            )
            and (
                any(
                    s
                    for s in game_state.senators
                    if s.faction
                    and s.faction.id == faction.id
                    and s.has_title(Senator.Title.PRESIDING_MAGISTRATE)
                )
                and not any(
                    f
                    for f in game_state.factions
                    if f.id != faction.id
                    and f.has_status_item(FactionStatusItem.PLAYED_TRIBUNE)
                )
                or faction.has_status_item(FactionStatusItem.PLAYED_TRIBUNE)
            )
            and censor_election_proposal_available(game_state)
        ):
            return faction
        return None

    def get_schema(
        self, snapshot: GameStateSnapshot, faction_id: int
    ) -> List[AvailableAction]:

        faction = self.is_allowed(snapshot, faction_id)
        if not faction:
            return []

        defeated_senator_ids = set()
        for sig in get_defeated_proposals(snapshot.game):
            for (mtype, frozen_params) in sig:
                if mtype == Measure.Type.ELECT_CENSOR:
                    sid = dict(frozen_params).get("senator")
                    if sid is not None:
                        defeated_senator_ids.add(sid)

        all_candidates, is_fallback = get_eligible_censor_candidates(snapshot.senators)

        candidate_senators = sorted(
            [s for s in all_candidates if s.id not in defeated_senator_ids],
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
                        "name": "Censor",
                        "group_by": "faction",
                        "options": [
                            {
                                "value": s.id,
                                "object_class": "senator",
                                "id": s.id,
                            }
                            for s in candidate_senators
                        ],
                    }
                ],
            )
        ]

    def get_pending_decision(
        self, snapshot: GameStateSnapshot, faction_id: int
    ) -> Optional[str]:
        return PendingDecisionDescription.NOMINATE_CENSOR

    def execute(
        self,
        game_id: int,
        faction_id: int,
        selection: Dict[str, Any],
        random_resolver: RandomResolver,
    ) -> ExecutionResult:

        game = Game.objects.get(id=game_id)
        faction = Faction.objects.get(game=game_id, id=faction_id)
        senators = Senator.objects.filter(game=game_id)
        senator_id = selection["Censor"]
        senator = senators.get(id=senator_id)

        motion = Motion.objects.create(
            game=game,
            status=Motion.Status.VOTING,
            turn=game.turn,
            owner=faction,
            vote_modifiers={},
        )
        Measure.objects.create(
            motion=motion,
            type=Measure.Type.ELECT_CENSOR,
            position=0,
            parameters={"senator": senator.id},
        )

        motion.add_senator_role(senator.id, Motion.SenatorRole.NAMED_IN_PROPOSAL)
        motion.save(update_fields=["senator_roles"])
        senator.add_status_item(Senator.StatusItem.NAMED_IN_PROPOSAL)
        senator.save()

        log_proposal(game_id, faction, game)

        return ExecutionResult(True)
