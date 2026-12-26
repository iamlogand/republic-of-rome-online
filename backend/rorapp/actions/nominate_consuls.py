from typing import Any, Dict, Optional, List
from rorapp.actions.meta.base import ActionBase, ExecutionResult
from rorapp.classes.random_resolver import RandomResolver
from rorapp.game_state.game_state_snapshot import GameStateSnapshot
from rorapp.helpers.cold.active_motion import get_defeated_measures, has_defeated_measure
from rorapp.helpers.hot.consul_candidates import get_eligible_consul_pairs
from rorapp.helpers.cold.proposal_available import consular_election_proposal_available
from rorapp.helpers.cold.senate_proposal import log_proposal
from rorapp.actions.helpers.cold.senate_proposal import faction_can_propose
from rorapp.actions.helpers.hot.senate_proposal import senate_open_for_proposals
from rorapp.actions.helpers.hot.senator_options import senator_option
from rorapp.actions.helpers.cold.create_voting_motion import create_voting_motion
from rorapp.models import AvailableAction, Faction, Game, Measure, Senator


class NominateConsulsAction(ActionBase):
    NAME = "Nominate consuls"
    POSITION = 0

    @classmethod
    def is_allowed(
        cls, game_state: GameStateSnapshot, faction_id: int
    ) -> Optional[Faction]:

        faction = game_state.get_faction(faction_id)
        if (
            faction
            and senate_open_for_proposals(game_state, Game.SubPhase.CONSULAR_ELECTION)
            and consular_election_proposal_available(game_state)
            and faction_can_propose(game_state, faction)
        ):
            return faction
        return None

    @classmethod
    def get_schema(
        cls, snapshot: GameStateSnapshot, faction: Faction
    ) -> List[AvailableAction]:
        pairs = get_eligible_consul_pairs(
            snapshot.senators, snapshot.defeated_measures
        )
        candidate_senators = sorted(
            {s for pair in pairs for s in pair},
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
                        "name": "Consul 1",
                        "group_by": "faction",
                        "options": [
                            senator_option(s, signals={"consul_1": s.id})
                            for s in candidate_senators
                        ],
                    },
                    {
                        "type": "select",
                        "name": "Consul 2",
                        "group_by": "faction",
                        "options": [
                            senator_option(s, conditions=[
                                {
                                    "value1": "signal:consul_1",
                                    "operation": "!=",
                                    "value2": s.id,
                                },
                            ])
                            for s in candidate_senators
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

        # Identify candidates
        senators = Senator.objects.filter(game=game_id)
        candidate_1_id = selection["Consul 1"]
        candidate_1 = senators.get(id=candidate_1_id)
        candidate_2_id = selection["Consul 2"]
        candidate_2 = senators.get(id=candidate_2_id)

        candidates = sorted([candidate_1, candidate_2], key=lambda s: s.id)

        for candidate in candidates:
            if (
                candidate.location != "Rome"
                or candidate.has_title(Senator.Title.ROME_CONSUL)
                or candidate.has_title(Senator.Title.FIELD_CONSUL)
                or candidate.has_title(Senator.Title.DICTATOR)
            ):
                return ExecutionResult(
                    False,
                    f"{candidate.display_name} is ineligible for consulship.",
                )

        # Check if these candidates were previously defeated
        if has_defeated_measure(
            get_defeated_measures(game),
            Measure.Type.ELECT_CONSULS,
            {"consul_1": candidates[0].id, "consul_2": candidates[1].id},
        ):
            return ExecutionResult(False, "This proposal was previously rejected.")

        # Create motion and measure
        params = {
            "consul_1": candidates[0].id,
            "consul_2": candidates[1].id,
        }
        names = sorted([candidates[0].display_name, candidates[1].display_name])
        create_voting_motion(
            game, faction, Measure.Type.ELECT_CONSULS, params,
            f"Elect consuls {names[0]} and {names[1]}",
            named_senators=candidates,
        )

        log_proposal(game_id, faction, game)

        return ExecutionResult(True)
