from typing import List, Tuple

from rorapp.game_state.game_state_projection import GameStateProjection
from rorapp.helpers.hot.prosecution_eligible import (
    get_minor_prosecution_reasons,
    has_minor_prosecution_target,
)
from rorapp.helpers.hot.senator_options import get_senator_options_with_availability
from rorapp.measures.meta.base import MeasureBase, ParameterSchema
import rorapp.measures.meta.measure_available_reasons as R
import rorapp.measures.meta.measure_validate_reasons as V
from rorapp.measures.helpers.cold.prosecution_voting import prepare_prosecution_for_voting
from rorapp.models import Game, Motion, Senator


class MinorProsecutionMeasure(MeasureBase):

    class PARAMETER_SCHEMA(ParameterSchema):
        accused: int | None = None
        prosecutor: int | None = None
        reason: str | None = None

    @classmethod
    def is_available(cls, projection: GameStateProjection) -> Tuple[bool, List[str]]:
        reasons = []
        if projection.game.sub_phase != Game.SubPhase.PROSECUTION:
            reasons.append(R.ONLY_PROSECUTION_SUB_PHASE)
        if projection.game.prosecutions_remaining < 1:
            reasons.append(R.NO_PROSECUTIONS_REMAINING)

        censor = next(
            (s for s in projection.senators if s.has_title(Senator.Title.CENSOR)),
            None,
        )
        if not censor:
            reasons.append(R.NO_CENSOR_IN_OFFICE)
        elif not has_minor_prosecution_target(
            projection.senators, projection.defeated_measures, censor.id
        ):
            reasons.append(R.NO_ELIGIBLE_MINOR_PROSECUTION)

        return len(reasons) == 0, reasons

    @classmethod
    def get_options(cls, projection: GameStateProjection) -> dict:
        censor = next(
            (s for s in projection.senators if s.has_title(Senator.Title.CENSOR)),
            None,
        )
        if not censor:
            return {"accused": [], "prosecutor": [], "reason": []}

        defeated = projection.defeated_measures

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
                reasons.append(R.NOT_IN_ROME)
            elif s.id == censor.id:
                reasons.append(R.CANNOT_PROSECUTE_CENSOR)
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
            errors.append(V.ACCUSED_REQUIRED)
        elif accused not in valid_accused_ids:
            errors.append(V.INVALID_ACCUSED)

        if prosecutor is None:
            errors.append(V.PROSECUTOR_REQUIRED)
        elif prosecutor not in valid_prosecutor_ids:
            errors.append(V.INVALID_PROSECUTOR)

        if reason is None:
            errors.append(V.PROSECUTION_REASON_REQUIRED)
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
                    errors.append(V.INVALID_PROSECUTION_REASON)

        if accused and prosecutor and accused == prosecutor:
            errors.append(V.ACCUSED_PROSECUTOR_MUST_DIFFER)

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
    def get_consent_senator_ids(
        cls, projection: GameStateProjection, parameters: dict, motion_owner_id: int
    ) -> List[int]:
        prosecutor_id = parameters.get("prosecutor")
        if not prosecutor_id:
            return []
        prosecutor = next((s for s in projection.senators if s.id == prosecutor_id), None)
        if not prosecutor:
            return []
        return [prosecutor.id]

    @classmethod
    def prepare_for_voting(
        cls, game: Game, motion: Motion, parameters: dict
    ) -> None:
        prepare_prosecution_for_voting(game, motion, parameters)

    @classmethod
    def project(cls, projection: GameStateProjection, parameters: dict) -> None:
        pass
