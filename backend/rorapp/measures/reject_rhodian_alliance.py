from typing import List, Tuple

from rorapp.game_state.game_state_projection import GameStateProjection
from rorapp.helpers.proposal_available import (
    REJECT_RHODIAN_ALLIANCE_PROPOSAL,
    rhodian_alliance_rejection_proposal_available,
)
from rorapp.helpers.rhodian_alliance import end_rhodian_alliance
from rorapp.helpers.unit_lists import unit_list_to_string
from rorapp.measures.meta.measure_base import MeasureBase, ParameterSchema
from rorapp.models import Game, Measure


class RejectRhodianAllianceMeasure(MeasureBase):

    class parameter_schema(ParameterSchema):
        pass

    @classmethod
    def is_available(cls, projection: GameStateProjection) -> Tuple[bool, List[str]]:
        reasons = []
        if projection.game.sub_phase != Game.SubPhase.OTHER_BUSINESS:
            reasons.append("Only available during other business")
        if not rhodian_alliance_rejection_proposal_available(projection):
            reasons.append("No Rhodian alliance to reject")
        return len(reasons) == 0, reasons

    @classmethod
    def get_options(cls, projection: GameStateProjection) -> dict:
        return {}

    @classmethod
    def sanitize(cls, options: dict, parameters: dict) -> dict:
        return dict(parameters)

    @classmethod
    def validate(cls, projection: GameStateProjection, parameters: dict) -> List[str]:
        return []

    @classmethod
    def get_description(cls, game_id: int, parameters: dict) -> str:
        return REJECT_RHODIAN_ALLIANCE_PROPOSAL

    @classmethod
    def get_named_senator_ids(cls, parameters: dict) -> List[int]:
        return []

    @classmethod
    def execute(
        cls, game_id: int, parameters: dict, measure: "Measure | None" = None
    ) -> None:
        """End the alliance via the helper, then record fleet numbers on the measure."""
        game = Game.objects.get(id=game_id)
        fleets = end_rhodian_alliance(game)
        fleet_numbers = sorted(f.number for f in fleets)
        if measure is not None:
            measure.parameters = {
                **parameters,
                "disbanded_fleet_numbers": fleet_numbers,
            }
            measure.save(update_fields=["parameters"])

    @classmethod
    def project(cls, projection: GameStateProjection, parameters: dict) -> None:
        count = projection.game.rhodian_fleets_owed

        # Sort fleets: unassigned first, then by number
        available_fleets = sorted(
            projection.fleets,
            key=lambda f: (f.campaign_id is not None, f.number),
        )
        fleets_to_remove = available_fleets[:count]

        for fleet in fleets_to_remove:
            projection.disbanded_fleet_numbers.append(fleet.number)
        projection.fleets = [
            f for f in projection.fleets if f not in fleets_to_remove
        ]

        for war in projection.wars:
            if war.rhodian_alliance:
                war.rhodian_alliance = False

        from rorapp.classes.game_effect_item import GameEffect

        projection.game.remove_effect(GameEffect.RHODIAN_ALLIANCE)
        projection.game.rhodian_alliance_rejectable = False
        projection.game.rhodian_fleets_owed = 0

        if fleets_to_remove:
            projection.log_messages.append(
                f"Rhodes recalled {unit_list_to_string([], fleets_to_remove)}, ending the alliance."
            )
        else:
            projection.log_messages.append("The Rhodian alliance ended.")
