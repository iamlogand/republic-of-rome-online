from typing import List, Tuple

from rorapp.game_state.game_state_projection import GameStateProjection
from rorapp.helpers.prosecution_eligible import has_major_prosecution_target
from rorapp.helpers.text import pluralize, possessive
from rorapp.measures.meta.measure_base import MeasureBase, ParameterSchema
from rorapp.models import Game, Log, Measure, Motion, Senator


class SpecialMajorProsecutionMeasure(MeasureBase):

    class parameter_schema(ParameterSchema):
        accused: int | None = None

    @classmethod
    def is_available(cls, projection: GameStateProjection) -> Tuple[bool, List[str]]:
        reasons = []
        if projection.game.sub_phase != Game.SubPhase.PROSECUTION:
            reasons.append("Only available during prosecution sub-phase")
        if projection.game.prosecutions_remaining != 2:
            reasons.append("Special major prosecution must be the first prosecution")

        censor = next(
            (s for s in projection.senators if s.has_title(Senator.Title.CENSOR)),
            None,
        )
        if not censor:
            reasons.append("No censor in office")
        elif not has_major_prosecution_target(
            projection.senators, projection.defeated_proposals, censor.id
        ):
            reasons.append("No senators eligible for special major prosecution")

        return len(reasons) == 0, reasons

    @classmethod
    def get_options(cls, projection: GameStateProjection) -> dict:
        censor = next(
            (s for s in projection.senators if s.has_title(Senator.Title.CENSOR)),
            None,
        )
        if not censor:
            return {"accused": []}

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

        return {
            "accused": [{"id": s.id} for s in eligible_accused],
        }

    @classmethod
    def sanitize(cls, options: dict, parameters: dict) -> dict:
        sanitized = dict(parameters)
        valid_accused_ids = {o["id"] for o in options.get("accused", [])}
        if sanitized.get("accused") not in valid_accused_ids:
            sanitized["accused"] = None
        return sanitized

    @classmethod
    def validate(cls, projection: GameStateProjection, parameters: dict) -> List[str]:
        errors = []
        options = cls.get_options(projection)
        valid_accused_ids = {o["id"] for o in options.get("accused", [])}

        accused = parameters.get("accused")
        if accused is None:
            errors.append("Accused senator is required")
        elif accused not in valid_accused_ids:
            errors.append("Invalid accused senator selected")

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
