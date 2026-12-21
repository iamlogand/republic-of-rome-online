from typing import List

from rorapp.game_state.game_state_projection import GameStateProjection
from rorapp.helpers.prosecution_eligible import (
    get_minor_prosecution_reasons,
    has_minor_prosecution_target,
)
from rorapp.helpers.senator_options import get_senator_options_with_availability
from rorapp.helpers.text import pluralize, possessive
from rorapp.measures.meta.measure_base import MeasureBase, ParameterSchema
from rorapp.models import Game, Log, Motion, Senator


class MinorProsecutionMeasure(MeasureBase):

    class parameter_schema(ParameterSchema):
        accused: int | None = None
        prosecutor: int | None = None
        reason: str | None = None

    @classmethod
    def is_available(cls, projection: GameStateProjection):
        reasons = []
        if projection.game.sub_phase != Game.SubPhase.PROSECUTION:
            reasons.append("Only available during prosecution sub-phase")
        if projection.game.prosecutions_remaining < 1:
            reasons.append("No prosecutions remaining")

        censor = next(
            (s for s in projection.senators if s.has_title(Senator.Title.CENSOR)),
            None,
        )
        if not censor:
            reasons.append("No censor in office")
        elif not has_minor_prosecution_target(
            projection.senators, projection.defeated_proposals, censor.id
        ):
            reasons.append("No senators eligible for minor prosecution")

        return len(reasons) == 0, reasons

    @classmethod
    def get_options(cls, projection: GameStateProjection) -> dict:
        censor = next(
            (s for s in projection.senators if s.has_title(Senator.Title.CENSOR)),
            None,
        )
        if not censor:
            return {"accused": [], "prosecutor": [], "reason": []}

        defeated = projection.defeated_proposals

        eligible_accused = []
        for senator in projection.senators:
            if (
                senator.alive
                and senator.location == "Rome"
                and senator.id != censor.id
                and get_minor_prosecution_reasons(senator, defeated)
            ):
                eligible_accused.append(senator)
        eligible_accused.sort(key=lambda s: s.family_name)

        eligible_prosecutors = sorted(
            [
                s
                for s in projection.senators
                if s.alive
                and s.faction_id
                and s.location == "Rome"
                and s.id != censor.id
            ],
            key=lambda s: s.family_name,
        )

        # Include per-accused reasons so the frontend can filter
        accused_options = [
            {
                "id": s.id,
                "reasons": get_minor_prosecution_reasons(s, defeated),
            }
            for s in eligible_accused
        ]

        # Collect all unique reasons across all accused
        all_reasons: list[str] = []
        for s in eligible_accused:
            for r in get_minor_prosecution_reasons(s, defeated):
                if r not in all_reasons:
                    all_reasons.append(r)

        reason_options = [
            {
                "id": r,
                "name": (
                    r[len("corruption via "):]
                    if r.startswith("corruption via ")
                    else r
                ),
            }
            for r in sorted(all_reasons)
        ]

        def prosecutor_ineligibility_reasons(s):
            reasons = []
            if s.location != "Rome":
                reasons.append("Not in Rome")
            elif s.id == censor.id:
                reasons.append("Currently the Censor")
            return reasons

        return {
            "accused": accused_options,
            "prosecutor": get_senator_options_with_availability(
                projection.senators, prosecutor_ineligibility_reasons
            ),
            "reason": reason_options,
        }

    @classmethod
    def sanitize(cls, options: dict, parameters: dict) -> dict:
        sanitized = dict(parameters)
        valid_accused_ids = {o["id"] for o in options.get("accused", [])}
        valid_prosecutor_ids = {o["id"] for o in options.get("prosecutor", []) if o.get("available", True)}
        valid_reasons = {o["id"] for o in options.get("reason", [])}

        if sanitized.get("accused") not in valid_accused_ids:
            sanitized["accused"] = None
        if sanitized.get("prosecutor") not in valid_prosecutor_ids:
            sanitized["prosecutor"] = None
        if sanitized.get("reason") not in valid_reasons:
            sanitized["reason"] = None

        # Clear reason if it's not valid for the selected accused
        accused_id = sanitized.get("accused")
        reason = sanitized.get("reason")
        if accused_id and reason:
            accused_option = next(
                (o for o in options.get("accused", []) if o["id"] == accused_id),
                None,
            )
            if accused_option and reason not in accused_option.get("reasons", []):
                sanitized["reason"] = None

        return sanitized

    @classmethod
    def validate(cls, projection: GameStateProjection, parameters: dict) -> List[str]:
        errors = []
        options = cls.get_options(projection)
        valid_accused_ids = {o["id"] for o in options.get("accused", [])}
        valid_prosecutor_ids = {o["id"] for o in options.get("prosecutor", []) if o.get("available", True)}

        accused = parameters.get("accused")
        prosecutor = parameters.get("prosecutor")
        reason = parameters.get("reason")

        if accused is None:
            errors.append("Accused senator is required")
        elif accused not in valid_accused_ids:
            errors.append("Invalid accused senator selected")

        if prosecutor is None:
            errors.append("Prosecutor is required")
        elif prosecutor not in valid_prosecutor_ids:
            errors.append("Invalid prosecutor selected")

        if reason is None:
            errors.append("Prosecution reason is required")
        else:
            # Validate reason is valid for the selected accused
            if accused:
                accused_option = next(
                    (
                        o
                        for o in options.get("accused", [])
                        if o["id"] == accused
                    ),
                    None,
                )
                if accused_option and reason not in accused_option.get(
                    "reasons", []
                ):
                    errors.append(
                        "Selected reason is not valid for the accused senator"
                    )

        if accused and prosecutor and accused == prosecutor:
            errors.append("Accused and prosecutor must be different senators")

        return errors

    @classmethod
    def get_description(cls, game_id: int, parameters: dict) -> str:
        accused = Senator.objects.get(game_id=game_id, id=parameters["accused"])
        reason = parameters.get("reason", "corruption in office")
        return f"Prosecute {accused.display_name} for {reason}"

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
