from typing import List

from rorapp.game_state.game_state_projection import GameStateProjection
from rorapp.helpers.prosecution_eligible import has_major_prosecution_target
from rorapp.helpers.senator_options import get_senator_options_with_availability
from rorapp.helpers.text import pluralize, possessive
from rorapp.measures.meta.measure_base import MeasureBase, ParameterSchema
import rorapp.measures.meta.measure_available_reasons as R
import rorapp.measures.meta.measure_validate_reasons as V
from rorapp.models import Game, Log, Measure, Motion, Senator


class MajorProsecutionMeasure(MeasureBase):

    class parameter_schema(ParameterSchema):
        accused: int | None = None
        prosecutor: int | None = None

    @classmethod
    def is_available(cls, projection: GameStateProjection):
        reasons = []
        if projection.game.sub_phase != Game.SubPhase.PROSECUTION:
            reasons.append(R.ONLY_PROSECUTION_SUB_PHASE)
        if projection.game.prosecutions_remaining != 2:
            reasons.append(R.MAJOR_PROSECUTION_MUST_BE_FIRST)

        censor = next(
            (s for s in projection.senators if s.has_title(Senator.Title.CENSOR)),
            None,
        )
        if not censor:
            reasons.append(R.NO_CENSOR_IN_OFFICE)
        elif not has_major_prosecution_target(
            projection.senators, projection.defeated_proposals, censor.id
        ):
            reasons.append(R.NO_ELIGIBLE_MAJOR_PROSECUTION)

        return len(reasons) == 0, reasons

    @classmethod
    def get_options(cls, projection: GameStateProjection) -> dict:
        censor = next(
            (s for s in projection.senators if s.has_title(Senator.Title.CENSOR)),
            None,
        )
        if not censor:
            return {"accused": [], "prosecutor": []}

        eligible_accused = sorted(
            [
                s
                for s in projection.senators
                if s.alive
                and s.location == "Rome"
                and s.id != censor.id
                and s.has_status_item(Senator.StatusItem.MAJOR_CORRUPT)
                and not projection.has_defeated_measure_match(
                    Measure.Type.MAJOR_PROSECUTION, {"accused": s.id}
                )
                and not projection.has_defeated_measure_match(
                    Measure.Type.SPECIAL_MAJOR_PROSECUTION, {"accused": s.id}
                )
            ],
            key=lambda s: s.family_name,
        )

        def prosecutor_ineligibility_reasons(s):
            reasons = []
            if s.location != "Rome":
                reasons.append(R.NOT_IN_ROME)
            elif s.id == censor.id:
                reasons.append(R.CANNOT_PROSECUTE_CENSOR)
            return reasons

        return {
            "accused": [{"id": s.id} for s in eligible_accused],
            "prosecutor": get_senator_options_with_availability(
                projection.senators, prosecutor_ineligibility_reasons
            ),
        }

    @classmethod
    def sanitize(cls, options: dict, parameters: dict) -> dict:
        sanitized = dict(parameters)
        valid_accused_ids = {o["id"] for o in options.get("accused", [])}
        valid_prosecutor_ids = {o["id"] for o in options.get("prosecutor", []) if o.get("available", True)}
        if sanitized.get("accused") not in valid_accused_ids:
            sanitized["accused"] = None
        if sanitized.get("prosecutor") not in valid_prosecutor_ids:
            sanitized["prosecutor"] = None
        return sanitized

    @classmethod
    def validate(cls, projection: GameStateProjection, parameters: dict) -> List[str]:
        errors = []
        options = cls.get_options(projection)
        valid_accused_ids = {o["id"] for o in options.get("accused", [])}
        valid_prosecutor_ids = {o["id"] for o in options.get("prosecutor", []) if o.get("available", True)}

        accused = parameters.get("accused")
        prosecutor = parameters.get("prosecutor")

        if accused is None:
            errors.append(V.ACCUSED_REQUIRED)
        elif accused not in valid_accused_ids:
            errors.append(V.INVALID_ACCUSED)

        if prosecutor is None:
            errors.append(V.PROSECUTOR_REQUIRED)
        elif prosecutor not in valid_prosecutor_ids:
            errors.append(V.INVALID_PROSECUTOR)

        if accused and prosecutor and accused == prosecutor:
            errors.append(V.ACCUSED_CANNOT_SELF_PROSECUTE)

        return errors

    @classmethod
    def get_description(cls, game_id: int, parameters: dict) -> str:
        accused = Senator.objects.get(game_id=game_id, id=parameters["accused"])
        return f"Prosecute {accused.display_name} for major corruption in office"

    @classmethod
    def get_named_senator_ids(cls, parameters: dict) -> List[int]:
        ids = []
        if parameters.get("accused"):
            ids.append(parameters["accused"])
        if parameters.get("prosecutor"):
            ids.append(parameters["prosecutor"])
        return ids

    @classmethod
    def prepare_for_voting(
        cls, game: Game, motion: Motion, parameters: dict
    ) -> None:
        senators = list(Senator.objects.filter(game=game, alive=True))
        accused_id = parameters.get("accused")
        prosecutor_id = parameters.get("prosecutor")

        accused = next((s for s in senators if s.id == accused_id), None)
        prosecutor = next((s for s in senators if s.id == prosecutor_id), None)
        if not accused or not prosecutor:
            return

        accused.add_status_item(Senator.StatusItem.ACCUSED)
        accused.save()

        prosecutor.add_status_item(Senator.StatusItem.CONSENT_REQUIRED)
        prosecutor.save()

        motion.add_senator_role(accused.id, Motion.SenatorRole.ACCUSED)
        motion.add_senator_role(prosecutor.id, Motion.SenatorRole.CONSENT_REQUIRED)
        motion.save(update_fields=["senator_roles"])

        motion.vote_modifiers["accused_influence_nay"] = accused.influence
        motion.save(update_fields=["vote_modifiers"])

        last_log = Log.objects.filter(game=game).order_by("-id").first()
        if last_log:
            last_log.text += (
                f" {prosecutor.display_name} must consent to serve as prosecutor."
            )
            last_log.save()

        if accused.influence > 0:
            Log.create_object(
                game.id,
                f"{possessive(accused.display_name)} influence adds "
                f"{pluralize(accused.influence, 'vote')} against the conviction.",
            )

    @classmethod
    def project(cls, projection: GameStateProjection, parameters: dict) -> None:
        pass
