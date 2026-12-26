from typing import Any, Dict, Optional, List
from rorapp.actions.meta.base import ActionBase, ExecutionResult
from rorapp.classes.random_resolver import RandomResolver
from rorapp.game_state.game_state_snapshot import GameStateSnapshot
from rorapp.helpers.cold.active_motion import get_defeated_measures, has_defeated_measure
from rorapp.helpers.cold.proposal_available import disbanding_forces_proposal_available
from rorapp.helpers.cold.senate_proposal import log_proposal
from rorapp.actions.helpers.cold.senate_proposal import faction_can_propose
from rorapp.actions.helpers.hot.senate_proposal import senate_open_for_proposals
from rorapp.helpers.cold.unit_lists import unit_list_to_string
from rorapp.actions.helpers.cold.create_voting_motion import create_voting_motion
from rorapp.models import AvailableAction, Faction, Fleet, Game, Legion, Measure


class ProposeDisbandingForcesAction(ActionBase):
    NAME = "Propose disbanding forces"
    POSITION = 2

    @classmethod
    def is_allowed(
        cls, game_state: GameStateSnapshot, faction_id: int
    ) -> Optional[Faction]:

        faction = game_state.get_faction(faction_id)
        if (
            faction
            and senate_open_for_proposals(game_state, Game.SubPhase.OTHER_BUSINESS)
            and faction_can_propose(game_state, faction)
            and disbanding_forces_proposal_available(game_state)
        ):
            return faction
        return None

    @classmethod
    def get_schema(
        cls, snapshot: GameStateSnapshot, faction: Faction
    ) -> List[AvailableAction]:

        disbandable_legions = sorted(
            [
                l
                for l in snapshot.legions
                if l.campaign_id is None and not l.recently_raised
            ],
            key=lambda l: l.number,
        )
        disbandable_fleets = sorted(
            [
                f
                for f in snapshot.fleets
                if f.campaign_id is None and not f.recently_raised
            ],
            key=lambda f: f.number,
        )

        return [
            AvailableAction(
                game=snapshot.game,
                faction=faction,
                base_name=cls.NAME,
                position=cls.POSITION,
                field_descriptors=[
                    {
                        "type": "multiselect",
                        "name": "Legions",
                        "options": [
                            {
                                "value": l.id,
                                "object_class": "legion",
                                "id": l.id,
                            }
                            for l in disbandable_legions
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
                            for f in disbandable_fleets
                        ],
                        "inline": True,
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

        legion_ids = selection["Legions"] if "Legions" in selection else []
        legions = Legion.objects.filter(game=game, id__in=legion_ids).order_by("number")
        if len(legion_ids) != len(legions):
            return ExecutionResult(False, "Invalid legions selected.")

        fleet_ids = selection["Fleets"] if "Fleets" in selection else []
        fleets = Fleet.objects.filter(game=game, id__in=fleet_ids).order_by("number")
        if len(fleet_ids) != len(fleets):
            return ExecutionResult(False, "Invalid fleets selected.")

        # Check that something is being disbanded
        if not legions and not fleets:
            return ExecutionResult(False, "No legions or fleets selected.")

        # Check that all forces are in the reserve (1.09.63)
        if any(l.campaign_id is not None for l in legions) or any(
            f.campaign_id is not None for f in fleets
        ):
            return ExecutionResult(
                False, "Only forces in the reserve can be disbanded."
            )

        # Check that no force was raised this senate phase (1.09.63)
        if any(l.recently_raised for l in legions) or any(
            f.recently_raised for f in fleets
        ):
            return ExecutionResult(
                False,
                "Forces that were raised this senate phase can't be disbanded.",
            )

        # Validate proposal
        if has_defeated_measure(
            get_defeated_measures(game),
            Measure.Type.DISBAND_FORCES,
            {"legion_ids": [l.id for l in legions], "fleet_ids": [f.id for f in fleets]},
        ):
            return ExecutionResult(False, "This proposal was previously rejected.")

        # Create motion and measure
        params = {
            "legion_ids": [l.id for l in legions],
            "fleet_ids": [f.id for f in fleets],
        }
        create_voting_motion(
            game, faction, Measure.Type.DISBAND_FORCES, params,
            f"Disband {unit_list_to_string(list(legions), list(fleets))}",
        )

        log_proposal(game_id, faction, game)

        return ExecutionResult(True)
