from typing import Any, Dict, Optional, List
from rorapp.actions.meta.base import ActionBase, ExecutionResult
from rorapp.classes.concession import Concession
from rorapp.classes.random_resolver import RandomResolver
from rorapp.game_state.game_state_snapshot import GameStateSnapshot
from rorapp.helpers.cold.game_properties import get_available_concessions
from rorapp.helpers.hot.game_properties import get_available_concessions as get_available_concessions_hot
from rorapp.helpers.cold.proposal_available import awarding_concession_proposal_available
from rorapp.helpers.cold.senate_proposal import log_proposal
from rorapp.actions.helpers.cold.senate_proposal import faction_can_propose
from rorapp.actions.helpers.hot.senate_proposal import senate_open_for_proposals
from rorapp.actions.helpers.hot.senator_options import senator_option
from rorapp.actions.helpers.cold.create_voting_motion import create_voting_motion
from rorapp.models import AvailableAction, Faction, Game, Measure, Senator


class ProposeAwardingConcessionAction(ActionBase):
    NAME = "Propose awarding concession"
    POSITION = 0

    @classmethod
    def is_allowed(
        cls, game_state: GameStateSnapshot, faction_id: int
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

    @classmethod
    def get_schema(
        cls, snapshot: GameStateSnapshot, faction: Faction
    ) -> List[AvailableAction]:

        senators = sorted(
            [
                s
                for s in snapshot.senators
                if s.faction and s.alive and s.location == "Rome"
            ],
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
                        "name": "Concession",
                        "options": [
                            {
                                "value": c,
                                "name": c,
                            }
                            for c in get_available_concessions_hot(snapshot.game, snapshot.defeated_measures)
                        ],
                    },
                    {
                        "type": "select",
                        "name": "Senator",
                        "group_by": "faction",
                        "options": [
                            senator_option(s)
                            for s in senators
                        ],
                    },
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

        # Parse concession
        concession_value = selection["Concession"]
        try:
            concession = Concession(concession_value)
        except ValueError:
            return ExecutionResult(False, "Invalid concession.")

        if concession_value not in get_available_concessions(game):
            return ExecutionResult(False, "Concession is not available.")

        # Get senator
        senator = Senator.objects.get(
            game=game_id, id=selection["Senator"], alive=True
        )

        # Create motion and measure
        params = {"concession": concession.value, "senator": senator.id}
        create_voting_motion(
            game, faction, Measure.Type.AWARD_CONCESSION, params,
            f"Award the {concession.value} concession to {senator.display_name}",
            named_senators=[senator],
        )

        log_proposal(game_id, faction, game)

        return ExecutionResult(True)
