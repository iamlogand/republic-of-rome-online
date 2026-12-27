from typing import List, Tuple

from rorapp.game_state.game_state_projection import GameStateProjection
from rorapp.helpers.hot.prosecution_eligible import has_major_prosecution_target
from rorapp.helpers.hot.senator_options import get_senator_options_with_availability
from rorapp.helpers.hot.text import pluralize, possessive
from rorapp.measures.meta.base import MeasureBase, ParameterSchema
import rorapp.measures.meta.measure_available_reasons as R
import rorapp.measures.meta.measure_validate_reasons as V
from rorapp.models import Game, Log, Measure, Motion, Senator


class SpecialMajorProsecutionMeasure(MeasureBase):

    class PARAMETER_SCHEMA(ParameterSchema):
        accused: int | None = None

    @classmethod
    def is_available(cls, projection: GameStateProjection) -> Tuple[bool, List[str]]:
        reasons = []
        if projection.game.sub_phase != Game.SubPhase.PROSECUTION:
            reasons.append(R.ONLY_PROSECUTION_SUB_PHASE)
        if projection.game.prosecutions_remaining != 2:
            reasons.append(R.SPECIAL_MAJOR_PROSECUTION_MUST_BE_FIRST)

        censor = next(
            (s for s in projection.senators if s.has_title(Senator.Title.CENSOR)),
            None,
        )
        if not censor:
            reasons.append(R.NO_CENSOR_IN_OFFICE)
        elif not has_major_prosecution_target(
            projection.senators, projection.defeated_measures, censor.id
        ):
            reasons.append(R.NO_ELIGIBLE_SPECIAL_MAJOR_PROSECUTION)

        return len(reasons) == 0, reasons

    @classmethod
    def get_options(cls, projection: GameStateProjection) -> dict:
        censor = next(
            (s for s in projection.senators if s.has_title(Senator.Title.CENSOR)),
            None,
        )
        if not censor:
            return {"accused": []}

        censor_id = censor.id

        defeated_accused_ids = {
            m.parameters.get("accused")
            for m in projection.defeated_measures
            if m.type in (Measure.Type.MAJOR_PROSECUTION, Measure.Type.SPECIAL_MAJOR_PROSECUTION)
        }

        def ineligibility(s):
            reasons = []
            if s.location != "Rome":
                reasons.append(R.NOT_IN_ROME)
            if s.id == censor_id:
                reasons.append(R.CANNOT_PROSECUTE_CENSOR)
            if not s.has_status_item(Senator.StatusItem.MAJOR_CORRUPT):
                reasons.append(R.NOT_CORRUPT_IN_OFFICE)
            if s.id in defeated_accused_ids:
                reasons.append(R.ALREADY_PROSECUTED_THIS_PHASE)
            return reasons

        return {
            "accused": get_senator_options_with_availability(
                projection.senators, ineligibility
            ),
        }

    @classmethod
    def sanitize(cls, options: dict, parameters: dict) -> dict:
        sanitized = dict(parameters)
        valid_accused_ids = {o["id"] for o in options.get("accused", []) if o.get("available", True)}
        if sanitized.get("accused") not in valid_accused_ids:
            sanitized["accused"] = None
        return sanitized

    @classmethod
    def validate(cls, projection: GameStateProjection, parameters: dict) -> List[str]:
        errors = []
        options = cls.get_options(projection)
        valid_accused_ids = {o["id"] for o in options.get("accused", []) if o.get("available", True)}

        accused = parameters.get("accused")
        if accused is None:
            errors.append(V.ACCUSED_REQUIRED)
        elif accused not in valid_accused_ids:
            errors.append(V.INVALID_ACCUSED)

        return errors

    @classmethod
    def get_description(cls, game_id: int, parameters: dict) -> str:
        accused = Senator.objects.get(game_id=game_id, id=parameters["accused"])
        reason = parameters.get("reason", "major corruption in office")
        return f"Prosecute {accused.display_name} for {reason}"

    @classmethod
    def get_named_senator_ids(cls, parameters: dict) -> List[int]:
        ids = []
        if parameters.get("accused"):
            ids.append(parameters["accused"])
        return ids

    @classmethod
    def prepare_for_voting(
        cls, game: Game, motion: Motion, parameters: dict
    ) -> None:
        accused_id = parameters.get("accused")
        if not accused_id:
            return

        accused = Senator.objects.get(game=game, id=accused_id)
        accused.add_status_item(Senator.StatusItem.ACCUSED)
        accused.save()

        motion.add_senator_role(accused_id, Motion.SenatorRole.ACCUSED)
        motion.save(update_fields=["senator_roles"])

        motion.vote_modifiers["accused_influence_nay"] = accused.influence
        motion.save(update_fields=["vote_modifiers"])

        if accused.influence > 0:
            Log.create_object(
                game.id,
                f"{possessive(accused.display_name)} influence adds "
                f"{pluralize(accused.influence, 'vote')} against the conviction.",
            )

    @classmethod
    def project(cls, projection: GameStateProjection, parameters: dict) -> None:
        pass
