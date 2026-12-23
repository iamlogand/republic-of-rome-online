from typing import Any, Dict, Optional, List
from rorapp.actions.meta.base import ActionBase
from rorapp.actions.meta.execution_result import ExecutionResult
from rorapp.classes.random_resolver import RandomResolver
from rorapp.game_state.game_state_live import GameStateLive
from rorapp.game_state.game_state_snapshot import GameStateSnapshot
from rorapp.helpers.consul_for_life import (
    CONSUL_FOR_LIFE_PREFIX,
    get_eligible_consul_for_life_candidates,
)
from rorapp.helpers.proposal_available import consul_for_life_proposal_available
from rorapp.helpers.senate_proposal import (
    faction_can_propose,
    log_proposal,
    senate_open_for_proposals,
)
from rorapp.models import AvailableAction, Faction, Game, Measure, Motion, Senator


class NominateConsulForLifeAction(ActionBase):
    NAME = "Nominate Consul for Life"
    POSITION = 0

    @classmethod
    def is_allowed(
        cls, game_state: GameStateLive | GameStateSnapshot, faction_id: int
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
            AvailableAction.objects.create(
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


    @classmethod
    def execute(
        cls,
        game_id: int,
        faction_id: int,
        selection: Dict[str, Any],
        random_resolver: RandomResolver,
    ) -> ExecutionResult:

        game = Game.objects.get(id=game_id)
        faction = Faction.objects.get(game=game_id, id=faction_id)
        senator = Senator.objects.get(game=game_id, id=selection["Consul for Life"])

        # Create motion and measure; existence of a NOMINATE_CONSUL_FOR_LIFE
        # measure tracks consul_for_life_proposed (1.09.721)
        motion = Motion.objects.create(
            game=game,
            status=Motion.Status.VOTING,
            turn=game.turn,
            owner=faction,
            vote_modifiers={},
        )
        params = {"senator": senator.id}
        Measure.objects.create(
            motion=motion,
            type=Measure.Type.NOMINATE_CONSUL_FOR_LIFE,
            position=0,
            parameters=params,
            canonical_parameters=params,
            description=f"{CONSUL_FOR_LIFE_PREFIX}{senator.display_name}",
        )

        motion.add_senator_role(senator.id, Motion.SenatorRole.NAMED_IN_PROPOSAL)
        motion.save(update_fields=["senator_roles"])
        senator.add_status_item(Senator.StatusItem.NAMED_IN_PROPOSAL)
        senator.save()

        log_proposal(game_id, faction, game)

        return ExecutionResult(True)
