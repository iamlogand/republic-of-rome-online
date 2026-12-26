from typing import List, Tuple

from rorapp.classes.concession import Concession
from rorapp.game_state.game_state_projection import GameStateProjection
from rorapp.helpers.hot.active_motion import has_unavailable_proposal
from rorapp.helpers.cold.proposal_available import awarding_concession_proposal_available
from rorapp.helpers.hot.senator_options import get_senator_options_with_availability
from rorapp.models.game import GameEffect
from rorapp.measures.meta.base import GroupType, MeasureBase, ParameterSchema
import rorapp.measures.meta.measure_available_reasons as R
import rorapp.measures.meta.measure_validate_reasons as V
from rorapp.models import Game, Measure, Senator


class AwardConcessionMeasure(MeasureBase):
    GROUP_TYPE = GroupType.CONCESSIONS
    ALLOW_MULTIPLE = True

    class PARAMETER_SCHEMA(ParameterSchema):
        concession: str | None = None
        senator: int | None = None

    @classmethod
    def is_available(cls, projection: GameStateProjection) -> Tuple[bool, List[str]]:
        reasons = []
        if projection.game.sub_phase != Game.SubPhase.OTHER_BUSINESS:
            reasons.append(R.ONLY_OTHER_BUSINESS)
        if not awarding_concession_proposal_available(projection):
            reasons.append(R.NO_CONCESSIONS_AVAILABLE)
        return len(reasons) == 0, reasons

    @classmethod
    def get_options(cls, projection: GameStateProjection) -> dict:
        game = projection.game
        concession_options = []
        for c in game.concessions:
            reasons = []
            if has_unavailable_proposal(
                projection.motions, game.turn, Measure.Type.AWARD_CONCESSION, {"concession": c}
            ):
                reasons.append(R.ALREADY_PROPOSED_THIS_TURN)
            if c == Concession.LAND_COMMISSIONER.value:
                no_active_bills = (
                    game.count_effect(GameEffect.LAND_BILL_1) == 0
                    and game.count_effect(GameEffect.LAND_BILL_2) == 0
                    and game.count_effect(GameEffect.LAND_BILL_3) == 0
                )
                if no_active_bills:
                    reasons.append(R.NO_ACTIVE_LAND_BILLS)
            concession_options.append({
                "id": c,
                "name": c,
                "available": len(reasons) == 0,
                "reasons": reasons,
            })

        senator_options = get_senator_options_with_availability(
            projection.senators,
            lambda s: [] if s.location == "Rome" else ["Not in Rome"],
        )

        return {
            "concession": concession_options,
            "senator": senator_options,
        }

    @classmethod
    def sanitize(cls, options: dict, parameters: dict) -> dict:
        sanitized = dict(parameters)
        valid_concession_ids = {o["id"] for o in options.get("concession", []) if o.get("available", True)}
        valid_senator_ids = {o["id"] for o in options.get("senator", []) if o.get("available", True)}
        if sanitized.get("concession") not in valid_concession_ids:
            sanitized["concession"] = None
        if sanitized.get("senator") not in valid_senator_ids:
            sanitized["senator"] = None
        return sanitized

    @classmethod
    def validate(cls, projection: GameStateProjection, parameters: dict) -> List[str]:
        errors = []
        options = cls.get_options(projection)
        valid_concession_ids = {o["id"] for o in options.get("concession", []) if o.get("available", True)}
        valid_senator_ids = {o["id"] for o in options.get("senator", []) if o.get("available", True)}

        concession = parameters.get("concession")
        senator = parameters.get("senator")

        if concession is None:
            errors.append(V.CONCESSION_REQUIRED)
        elif concession not in valid_concession_ids:
            errors.append(V.INVALID_CONCESSION)

        if senator is None:
            errors.append(V.SENATOR_REQUIRED)
        elif senator not in valid_senator_ids:
            errors.append(V.INVALID_SENATOR)

        if concession and senator:
            if projection.has_defeated_measure(
                Measure.Type.AWARD_CONCESSION, {"concession": concession, "senator": senator}
            ):
                errors.append(V.PREVIOUSLY_REJECTED)

        return errors

    @classmethod
    def get_description(cls, game_id: int, parameters: dict) -> str:
        senator = Senator.objects.get(game_id=game_id, id=parameters["senator"], alive=True)
        return f"Award the {parameters['concession']} concession to {senator.display_name}"

    @classmethod
    def get_named_senator_ids(cls, parameters: dict) -> List[int]:
        ids = []
        if parameters.get("senator"):
            ids.append(parameters["senator"])
        return ids

    @classmethod
    def project(cls, projection: GameStateProjection, parameters: dict) -> None:
        concession_value = parameters.get("concession")
        senator_id = parameters.get("senator")

        senator = next(
            (s for s in projection.senators if s.id == senator_id), None
        )
        if not senator or not concession_value:
            return

        concession = Concession(concession_value)
        projection.game.remove_concession(concession)
        senator.add_concession(concession)

        faction = next(
            (f for f in projection.factions if f.id == senator.faction_id), None
        )
        if not faction:
            raise ValueError(f"Senator {senator.display_name} has no faction")
        projection.log_messages.append(
            f"{senator.display_name} of {faction.display_name} was awarded the {concession.value} concession."
        )
