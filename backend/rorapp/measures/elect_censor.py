from typing import List, Tuple

from rorapp.game_state.game_state_projection import GameStateProjection
from rorapp.helpers.hot.measure import canonical_parameters
from rorapp.helpers.hot.censor_candidates import get_eligible_censor_candidates
from rorapp.measures.helpers.hot.censor_candidates import get_censor_candidates_with_availability
from rorapp.measures.meta.base import MeasureBase, ParameterSchema
import rorapp.measures.meta.measure_available_reasons as R
import rorapp.measures.meta.measure_validate_reasons as V
from rorapp.models import Game, Senator


class ElectCensorMeasure(MeasureBase):

    class PARAMETER_SCHEMA(ParameterSchema):
        senator: int | None = None

    @classmethod
    def is_available(cls, projection: GameStateProjection) -> Tuple[bool, List[str]]:
        options = cls.get_options(projection)
        reasons = []
        if projection.game.sub_phase != Game.SubPhase.CENSOR_ELECTION:
            reasons.append(R.ONLY_CENSOR_ELECTION)
        available_options = [o for o in options["senator"] if o.get("available", True)]
        if len(available_options) < 1:
            reasons.append(R.NO_ELIGIBLE_CENSOR_CANDIDATES)
        return len(reasons) == 0, reasons

    @classmethod
    def get_options(cls, projection: GameStateProjection) -> dict:
        from rorapp.models import Measure

        defeated_senator_ids = set()
        for m in projection.defeated_measures:
            if m.type == Measure.Type.ELECT_CENSOR:
                sid = canonical_parameters(m).get("senator")
                if sid is not None:
                    defeated_senator_ids.add(sid)
        return {
            "senator": get_censor_candidates_with_availability(
                projection.senators, defeated_senator_ids
            )
        }

    @classmethod
    def sanitize(cls, options: dict, parameters: dict) -> dict:
        sanitized = dict(parameters)
        valid_ids = {o["id"] for o in options["senator"] if o.get("available", True)}
        if sanitized.get("senator") not in valid_ids:
            sanitized["senator"] = None
        return sanitized

    @classmethod
    def validate(cls, projection: GameStateProjection, parameters: dict) -> List[str]:
        errors = []
        options = cls.get_options(projection)
        valid_ids = {o["id"] for o in options["senator"] if o.get("available", True)}

        senator = parameters.get("senator")
        if senator is None:
            errors.append(V.CENSOR_CANDIDATE_REQUIRED)
        elif senator not in valid_ids:
            errors.append(V.INVALID_CENSOR_CANDIDATE)

        return errors

    @classmethod
    def get_description(cls, game_id: int, parameters: dict) -> str:
        senator = Senator.objects.get(game_id=game_id, id=parameters["senator"])
        return f"Elect Censor {senator.display_name}"

    @classmethod
    def get_named_senator_ids(cls, parameters: dict) -> List[int]:
        ids = []
        if parameters.get("senator"):
            ids.append(parameters["senator"])
        return ids

    @classmethod
    def project(cls, projection: GameStateProjection, parameters: dict) -> None:
        senator_id = parameters.get("senator")
        senator = next((s for s in projection.senators if s.id == senator_id), None)
        if not senator:
            return

        senator.add_status_item(Senator.StatusItem.INCOMING_CENSOR)
