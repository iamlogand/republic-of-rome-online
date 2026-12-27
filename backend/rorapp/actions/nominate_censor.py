from typing import Any, Dict, Optional, List
from rorapp.actions.meta.base import ActionBase, ExecutionResult
from rorapp.classes.random_resolver import RandomResolver
from rorapp.game_state.game_state_snapshot import GameStateSnapshot
from rorapp.helpers.hot.censor_candidates import get_eligible_censor_candidates
from rorapp.helpers.hot.measure import canonical_parameters
from rorapp.helpers.cold.proposal_available import censor_election_proposal_available
from rorapp.helpers.cold.senate_proposal import log_proposal
from rorapp.actions.helpers.cold.senate_proposal import faction_can_propose
from rorapp.actions.helpers.hot.senate_proposal import senate_open_for_proposals
from rorapp.actions.helpers.hot.senator_options import senator_option
from rorapp.actions.helpers.cold.create_voting_motion import create_voting_motion
from rorapp.models import AvailableAction, Faction, Game, Measure, Senator


class NominateCensorAction(ActionBase):
    NAME = "Nominate Censor"
    POSITION = 0

    @classmethod
    def is_allowed(
        cls, game_state: GameStateSnapshot, faction_id: int
    ) -> Optional[Faction]:

        faction = game_state.get_faction(faction_id)
        if (
            faction
            and senate_open_for_proposals(game_state, Game.SubPhase.CENSOR_ELECTION)
            and faction_can_propose(game_state, faction)
            and censor_election_proposal_available(game_state)
        ):
            return faction
        return None

    @classmethod
    def get_schema(
        cls, snapshot: GameStateSnapshot, faction: Faction
    ) -> List[AvailableAction]:
        defeated_senator_ids = set()
        for m in snapshot.defeated_measures:
            if m.type == Measure.Type.ELECT_CENSOR:
                sid = canonical_parameters(m).get("senator")
                if sid is not None:
                    defeated_senator_ids.add(sid)

        all_candidates, is_fallback = get_eligible_censor_candidates(snapshot.senators)

        candidate_senators = sorted(
            [s for s in all_candidates if s.id not in defeated_senator_ids],
            key=lambda s: s.family_name,
        )

        return [
            AvailableAction(
                game=snapshot.game,
                faction=faction,
                base_name=cls.NAME,
                position=cls.POSITION,
                field_descriptors=[
                    {
                        "type": "select",
                        "name": "Censor",
                        "group_by": "faction",
                        "options": [
                            senator_option(s)
                            for s in candidate_senators
                        ],
                    }
                ],
            )
        ]


    @classmethod
    def execute(
        cls,
        game_id: int,
        faction_id: int,
        snapshot: GameStateSnapshot,
        selection: Dict[str, Any],
        random_resolver: RandomResolver,
    ) -> ExecutionResult:

        game = Game.objects.get(id=game_id)
        faction = Faction.objects.get(game=game_id, id=faction_id)
        senators = Senator.objects.filter(game=game_id)
        senator_id = selection["Censor"]
        senator = senators.get(id=senator_id)

        params = {"senator": senator.id}
        create_voting_motion(
            game, faction, Measure.Type.ELECT_CENSOR, params,
            named_senators=[senator],
        )

        log_proposal(game_id, faction, game)

        return ExecutionResult(True)
