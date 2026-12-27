from typing import List, Tuple

from rorapp.game_state.game_state_projection import GameStateProjection
from rorapp.helpers.hot.measure import canonical_parameters
from rorapp.helpers.hot.consul_for_life import (
    CONSUL_FOR_LIFE_PREFIX,
    ELECTION_INFLUENCE_REQUIRED,
    get_consul_for_life,
    get_eligible_consul_for_life_candidates,
)
from rorapp.helpers.cold.proposal_available import consul_for_life_proposal_available
from rorapp.helpers.hot.senator_options import get_senator_options_with_availability
from rorapp.measures.meta.base import MeasureBase, ParameterSchema
import rorapp.measures.meta.measure_available_reasons as R
import rorapp.measures.meta.measure_validate_reasons as V
from rorapp.models import Game, Measure, Senator


class NominateConsulForLifeMeasure(MeasureBase):

    class PARAMETER_SCHEMA(ParameterSchema):
        senator: int | None = None

    @classmethod
    def is_available(cls, projection: GameStateProjection) -> Tuple[bool, List[str]]:
        reasons = []
        if projection.game.sub_phase not in (
            Game.SubPhase.CENSOR_ELECTION,
            Game.SubPhase.DICTATOR_ELECTION,
            Game.SubPhase.OTHER_BUSINESS,
        ):
            reasons.append(R.ONLY_CENSOR_DICTATOR_OR_OTHER_BUSINESS)
        if not consul_for_life_proposal_available(projection):
            reasons.append(R.CONSUL_FOR_LIFE_NOT_AVAILABLE)
        return len(reasons) == 0, reasons

    @classmethod
    def get_options(cls, projection: GameStateProjection) -> dict:
        defeated_senator_ids: set[int] = set()
        for m in projection.defeated_measures:
            if m.type == Measure.Type.NOMINATE_CONSUL_FOR_LIFE:
                senator_id = canonical_parameters(m).get("senator")
                if senator_id is not None:
                    defeated_senator_ids.add(senator_id)

        def ineligibility_reasons(s):
            reasons = []
            if s.location != "Rome":
                reasons.append(R.NOT_IN_ROME)
            if s.influence < ELECTION_INFLUENCE_REQUIRED:
                reasons.append(R.needs_influence(ELECTION_INFLUENCE_REQUIRED))
            if s.id in defeated_senator_ids:
                reasons.append(R.PREVIOUSLY_DEFEATED_AS_CANDIDATE)
            return reasons

        return {
            "senator": get_senator_options_with_availability(
                projection.senators, ineligibility_reasons
            )
        }

    @classmethod
    def sanitize(cls, options: dict, parameters: dict) -> dict:
        sanitized = dict(parameters)
        valid_ids = {o["id"] for o in options.get("senator", []) if o.get("available", True)}
        if sanitized.get("senator") not in valid_ids:
            sanitized["senator"] = None
        return sanitized

    @classmethod
    def validate(cls, projection: GameStateProjection, parameters: dict) -> List[str]:
        errors = []
        options = cls.get_options(projection)
        valid_ids = {o["id"] for o in options.get("senator", []) if o.get("available", True)}

        senator = parameters.get("senator")
        if senator is None:
            errors.append(V.CONSUL_FOR_LIFE_CANDIDATE_REQUIRED)
        elif senator not in valid_ids:
            errors.append(V.INVALID_CANDIDATE)

        return errors

    @classmethod
    def get_description(cls, game_id: int, parameters: dict) -> str:
        senator = Senator.objects.get(game_id=game_id, id=parameters["senator"])
        return f"{CONSUL_FOR_LIFE_PREFIX}{senator.display_name}"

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

        # Only grant if no existing Consul for Life
        if get_consul_for_life(projection.senators) is not None:
            return

        senator.add_title(Senator.Title.CONSUL_FOR_LIFE)
        projection.consul_for_life_proposed = True

        faction = next(
            (f for f in projection.factions if f.id == senator.faction_id), None
        )
        if faction:
            projection.log_messages.append(
                f"{senator.display_name} of {faction.display_name} was elected Consul for Life."
            )
