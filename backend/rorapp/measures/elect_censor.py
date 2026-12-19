from typing import List

from rorapp.game_state.game_state_projection import GameStateProjection
from rorapp.helpers.censor_candidates import get_eligible_censor_candidates
from rorapp.measures.meta.measure_base import MeasureBase, ParameterSchema
from rorapp.models import Game, Senator


class ElectCensorMeasure(MeasureBase):

    class parameter_schema(ParameterSchema):
        senator: int | None = None

    @classmethod
    def is_available(cls, projection: GameStateProjection):
        options = cls.get_options(projection)
        reasons = []
        if projection.game.sub_phase != Game.SubPhase.CENSOR_ELECTION:
            reasons.append("Only available during censor election")
        if len(options["senator"]) < 1:
            reasons.append("No eligible censor candidates")
        return len(reasons) == 0, reasons

    @classmethod
    def get_options(cls, projection: GameStateProjection) -> dict:
        candidates, _is_fallback = get_eligible_censor_candidates(
            projection.senators
        )
        defeated_names = {
            p[len("Elect Censor "):]
            for p in projection.game.defeated_proposals
            if p.startswith("Elect Censor ")
        }
        candidates_sorted = sorted(
            [s for s in candidates if s.display_name not in defeated_names],
            key=lambda s: s.family_name,
        )
        options_list = [
            {"id": s.id, "object_class": "senator"} for s in candidates_sorted
        ]
        return {"senator": options_list}

    @classmethod
    def sanitize(cls, options: dict, parameters: dict) -> dict:
        sanitized = dict(parameters)
        valid_ids = {o["id"] for o in options["senator"]}
        if sanitized.get("senator") not in valid_ids:
            sanitized["senator"] = None
        return sanitized

    @classmethod
    def validate(cls, projection: GameStateProjection, parameters: dict) -> List[str]:
        errors = []
        options = cls.get_options(projection)
        valid_ids = {o["id"] for o in options["senator"]}

        senator = parameters.get("senator")
        if senator is None:
            errors.append("Censor candidate is required")
        elif senator not in valid_ids:
            errors.append("Invalid censor candidate selected")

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
        senator = next(
            (s for s in projection.senators if s.id == senator_id), None
        )
        if not senator:
            return

        senator.add_status_item(Senator.StatusItem.INCOMING_CENSOR)
