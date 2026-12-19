from typing import List, Tuple

from rorapp.game_state.game_state_projection import GameStateProjection
from rorapp.helpers.consul_for_life import (
    CONSUL_FOR_LIFE_PREFIX,
    get_consul_for_life,
    get_eligible_consul_for_life_candidates,
)
from rorapp.helpers.proposal_available import consul_for_life_proposal_available
from rorapp.measures.meta.measure_base import MeasureBase, ParameterSchema
from rorapp.models import Game, Senator


class NominateConsulForLifeMeasure(MeasureBase):

    class parameter_schema(ParameterSchema):
        senator: int | None = None

    @classmethod
    def is_available(cls, projection: GameStateProjection) -> Tuple[bool, List[str]]:
        reasons = []
        if projection.game.sub_phase not in (
            Game.SubPhase.CENSOR_ELECTION,
            Game.SubPhase.DICTATOR_ELECTION,
            Game.SubPhase.OTHER_BUSINESS,
        ):
            reasons.append(
                "Only available during censor election, dictator election, or other business"
            )
        if not consul_for_life_proposal_available(projection):
            reasons.append("Consul for Life nomination is not available")
        return len(reasons) == 0, reasons

    @classmethod
    def get_options(cls, projection: GameStateProjection) -> dict:
        candidates = get_eligible_consul_for_life_candidates(projection.senators)
        defeated_names = {
            p[len(CONSUL_FOR_LIFE_PREFIX) :]
            for p in projection.game.defeated_proposals
            if p.startswith(CONSUL_FOR_LIFE_PREFIX)
        }
        candidates = sorted(
            [s for s in candidates if s.display_name not in defeated_names],
            key=lambda s: s.family_name,
        )
        return {
            "senator": [
                {"id": s.id, "object_class": "senator"} for s in candidates
            ]
        }

    @classmethod
    def sanitize(cls, options: dict, parameters: dict) -> dict:
        sanitized = dict(parameters)
        valid_ids = {o["id"] for o in options.get("senator", [])}
        if sanitized.get("senator") not in valid_ids:
            sanitized["senator"] = None
        return sanitized

    @classmethod
    def validate(cls, projection: GameStateProjection, parameters: dict) -> List[str]:
        errors = []
        options = cls.get_options(projection)
        valid_ids = {o["id"] for o in options.get("senator", [])}

        senator = parameters.get("senator")
        if senator is None:
            errors.append("Consul for Life candidate is required")
        elif senator not in valid_ids:
            errors.append("Invalid candidate selected")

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
        projection.game.consul_for_life_proposed = True

        faction = next(
            (f for f in projection.factions if f.id == senator.faction_id), None
        )
        if faction:
            projection.log_messages.append(
                f"{senator.display_name} of {faction.display_name} was elected Consul for Life."
            )
