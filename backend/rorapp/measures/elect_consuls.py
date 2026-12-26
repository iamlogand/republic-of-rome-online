from typing import List, Tuple

from rorapp.game_state.game_state_projection import GameStateProjection
from rorapp.helpers.hot.consul_candidates import get_eligible_consul_pairs
from rorapp.measures.helpers.hot.consul_candidates import get_consul_candidates_with_availability
from rorapp.measures.meta.base import GroupType, MeasureBase, ParameterSchema
import rorapp.measures.meta.measure_available_reasons as R
import rorapp.measures.meta.measure_validate_reasons as V
from rorapp.models import Game, Senator


class ElectConsulsMeasure(MeasureBase):
    GROUP_TYPE = GroupType.NONE

    class PARAMETER_SCHEMA(ParameterSchema):
        consul_1: int | None = None
        consul_2: int | None = None

    @classmethod
    def is_available(cls, projection: GameStateProjection) -> Tuple[bool, List[str]]:
        options = cls.get_options(projection)
        reasons = []
        if projection.game.sub_phase != Game.SubPhase.CONSULAR_ELECTION:
            reasons.append(R.ONLY_CONSULAR_ELECTION)
        available_options = [o for o in options["consul_1"] if o.get("available", True)]
        if len(available_options) < 2:
            reasons.append(R.NOT_ENOUGH_ELIGIBLE_SENATORS)
        return len(reasons) == 0, reasons

    @classmethod
    def get_options(cls, projection: GameStateProjection) -> dict:
        options_list = get_consul_candidates_with_availability(projection.senators)
        return {
            "consul_1": options_list,
            "consul_2": options_list,
        }

    @classmethod
    def sanitize(cls, options: dict, parameters: dict) -> dict:
        sanitized = dict(parameters)
        valid_ids = {o["id"] for o in options["consul_1"] if o.get("available", True)}
        if sanitized.get("consul_1") not in valid_ids:
            sanitized["consul_1"] = None
        if sanitized.get("consul_2") not in valid_ids:
            sanitized["consul_2"] = None
        return sanitized

    @classmethod
    def validate(cls, projection: GameStateProjection, parameters: dict) -> List[str]:
        errors = []
        options = cls.get_options(projection)
        valid_ids = {o["id"] for o in options["consul_1"] if o.get("available", True)}

        consul_1 = parameters.get("consul_1")
        consul_2 = parameters.get("consul_2")

        if consul_1 is None:
            errors.append(V.FIRST_CONSUL_REQUIRED)
        elif consul_1 not in valid_ids:
            errors.append(V.INVALID_FIRST_CONSUL)

        if consul_2 is None:
            errors.append(V.SECOND_CONSUL_REQUIRED)
        elif consul_2 not in valid_ids:
            errors.append(V.INVALID_SECOND_CONSUL)

        if consul_1 and consul_2 and consul_1 == consul_2:
            errors.append(V.CONSULS_MUST_DIFFER)

        if consul_1 and consul_2 and consul_1 != consul_2:
            from rorapp.models import Measure

            if projection.has_defeated_measure(
                Measure.Type.ELECT_CONSULS, {"consul_1": consul_1, "consul_2": consul_2}
            ):
                errors.append(V.PREVIOUSLY_REJECTED)

        return errors

    @classmethod
    def canonical_params(cls, params: dict) -> dict:
        """Normalise consul_1/consul_2 so the lower ID is always consul_1.

        This ensures that the same pair of senators produces the same key
        regardless of which one was labelled consul_1 by the submitter.
        """
        c1 = params.get("consul_1")
        c2 = params.get("consul_2")
        if c1 is not None and c2 is not None and c1 > c2:
            return {"consul_1": c2, "consul_2": c1}
        return params

    @classmethod
    def get_description(cls, game_id: int, parameters: dict) -> str:
        consul_1 = Senator.objects.get(game_id=game_id, id=parameters["consul_1"])
        consul_2 = Senator.objects.get(game_id=game_id, id=parameters["consul_2"])
        names = sorted([consul_1.display_name, consul_2.display_name])
        return f"Elect consuls {names[0]} and {names[1]}"

    @classmethod
    def get_named_senator_ids(cls, parameters: dict) -> List[int]:
        ids = []
        if parameters.get("consul_1"):
            ids.append(parameters["consul_1"])
        if parameters.get("consul_2"):
            ids.append(parameters["consul_2"])
        return ids

    @classmethod
    def project(cls, projection: GameStateProjection, parameters: dict) -> None:
        consul_1_id = parameters.get("consul_1")
        consul_2_id = parameters.get("consul_2")

        consul_1 = next(
            (s for s in projection.senators if s.id == consul_1_id and s.alive),
            None,
        )
        consul_2 = next(
            (s for s in projection.senators if s.id == consul_2_id and s.alive),
            None,
        )
        if not consul_1 or not consul_2:
            return

        consul_1.add_status_item(Senator.StatusItem.INCOMING_CONSUL)
        consul_2.add_status_item(Senator.StatusItem.INCOMING_CONSUL)

        names = sorted([consul_1.display_name, consul_2.display_name])
        projection.log_messages.append(
            f"{names[0]} and {names[1]} were elected as the new consuls."
        )
