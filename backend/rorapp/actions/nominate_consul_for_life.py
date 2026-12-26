from typing import Any, Dict, Optional, List
from rorapp.actions.meta.base import ActionBase, ExecutionResult
from rorapp.classes.random_resolver import RandomResolver
from rorapp.game_state.game_state_snapshot import GameStateSnapshot
from rorapp.helpers.hot.consul_for_life import (
    CONSUL_FOR_LIFE_PREFIX,
    get_eligible_consul_for_life_candidates,
)
from rorapp.helpers.cold.proposal_available import consul_for_life_proposal_available
from rorapp.helpers.cold.senate_proposal import log_proposal
from rorapp.actions.helpers.cold.senate_proposal import faction_can_propose
from rorapp.actions.helpers.hot.senate_proposal import senate_open_for_proposals
from rorapp.actions.helpers.hot.senator_options import senator_option
from rorapp.actions.helpers.cold.create_voting_motion import create_voting_motion
from rorapp.models import AvailableAction, Faction, Game, Measure, Senator


class NominateConsulForLifeAction(ActionBase):
    NAME = "Nominate Consul for Life"
    POSITION = 0

    @classmethod
    def is_allowed(
        cls, game_state: GameStateSnapshot, faction_id: int
    ) -> Optional[Faction]:

        faction = game_state.get_faction(faction_id)
        # Consul for Life may be nominated at any point after the consular
        # elections, except while the Censor is presiding magistrate during
        # prosecutions (1.09.821)
        if (
            faction
            and senate_open_for_proposals(
                game_state,
                Game.SubPhase.DICTATOR_ELECTION,
                Game.SubPhase.CENSOR_ELECTION,
                Game.SubPhase.OTHER_BUSINESS,
            )
            and faction_can_propose(game_state, faction)
            and consul_for_life_proposal_available(game_state)
        ):
            return faction
        return None

    @classmethod
    def get_schema(
        cls, snapshot: GameStateSnapshot, faction: Faction
    ) -> List[AvailableAction]:
        candidate_senators = sorted(
            get_eligible_consul_for_life_candidates(snapshot.senators),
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
                        "name": "Consul for Life",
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
        senator = Senator.objects.get(game=game_id, id=selection["Consul for Life"])

        # Create motion and measure; existence of a NOMINATE_CONSUL_FOR_LIFE
        # measure tracks consul_for_life_proposed (1.09.721)
        params = {"senator": senator.id}
        create_voting_motion(
            game, faction, Measure.Type.NOMINATE_CONSUL_FOR_LIFE, params,
            f"{CONSUL_FOR_LIFE_PREFIX}{senator.display_name}",
            named_senators=[senator],
        )

        log_proposal(game_id, faction, game)

        return ExecutionResult(True)
