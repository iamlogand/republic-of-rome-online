from typing import List, Tuple

from rorapp.game_state.game_state_projection import GameStateProjection
from rorapp.helpers.cold.proposal_available import rhodian_alliance_rejection_proposal_available
from rorapp.helpers.cold.unit_lists import unit_list_to_string
from rorapp.measures.meta.base import MeasureBase, ParameterSchema
import rorapp.measures.meta.measure_available_reasons as R
from rorapp.models import Game


class RejectRhodianAllianceMeasure(MeasureBase):

    class PARAMETER_SCHEMA(ParameterSchema):
        pass

    @classmethod
    def is_available(cls, projection: GameStateProjection) -> Tuple[bool, List[str]]:
        reasons = []
        if projection.game.sub_phase != Game.SubPhase.OTHER_BUSINESS:
            reasons.append(R.ONLY_OTHER_BUSINESS)
        if not rhodian_alliance_rejection_proposal_available(projection):
            reasons.append(R.NO_RHODIAN_ALLIANCE)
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
        return "Reject the Rhodian alliance"

    @classmethod
    def get_named_senator_ids(cls, parameters: dict) -> List[int]:
        return []

    @classmethod
    def project(cls, projection: GameStateProjection, parameters: dict) -> None:
        count = projection.game.rhodian_fleets_owed

        # Sort fleets: unassigned first, then by number
        available_fleets = sorted(
            projection.fleets,
            key=lambda f: (f.campaign_id is not None, f.number),
        )
        fleets_to_remove = available_fleets[:count]

        # Record fleet IDs so get_disbanded_numbers can find them after persist.
        # We update the dict in-place intentionally: execute_motion persists
        # measure.parameters after project(), so this value reaches the DB.
        parameters["fleet_ids"] = [f.id for f in fleets_to_remove]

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
