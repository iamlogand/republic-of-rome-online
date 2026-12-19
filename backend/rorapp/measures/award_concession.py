from typing import List, Tuple

from rorapp.classes.concession import Concession
from rorapp.game_state.game_state_projection import GameStateProjection
from rorapp.helpers.proposal_available import awarding_concession_proposal_available
from rorapp.measures.meta.measure_base import GroupType, MeasureBase, ParameterSchema
from rorapp.models import Game, Senator


class AwardConcessionMeasure(MeasureBase):
    group_type = GroupType.CONCESSIONS

    class parameter_schema(ParameterSchema):
        concession: str | None = None
        senator: int | None = None

    @classmethod
    def is_available(cls, projection: GameStateProjection) -> Tuple[bool, List[str]]:
        reasons = []
        if projection.game.sub_phase != Game.SubPhase.OTHER_BUSINESS:
            reasons.append("Only available during other business")
        if not awarding_concession_proposal_available(projection):
            reasons.append("No concessions available to award")
        return len(reasons) == 0, reasons

    @classmethod
    def get_options(cls, projection: GameStateProjection) -> dict:
        concession_options = [
            {"id": c, "name": c}
            for c in projection.game.available_concessions
        ]

        senator_options = [
            {"id": s.id, "object_class": "senator"}
            for s in sorted(
                [
                    s
                    for s in projection.senators
                    if s.faction_id and s.alive and s.location == "Rome"
                ],
                key=lambda s: s.family_name,
            )
        ]

        return {
            "concession": concession_options,
            "senator": senator_options,
        }

    @classmethod
    def sanitize(cls, options: dict, parameters: dict) -> dict:
        sanitized = dict(parameters)
        valid_concession_ids = {o["id"] for o in options.get("concession", [])}
        valid_senator_ids = {o["id"] for o in options.get("senator", [])}
        if sanitized.get("concession") not in valid_concession_ids:
            sanitized["concession"] = None
        if sanitized.get("senator") not in valid_senator_ids:
            sanitized["senator"] = None
        return sanitized

    @classmethod
    def validate(cls, projection: GameStateProjection, parameters: dict) -> List[str]:
        errors = []
        options = cls.get_options(projection)
        valid_concession_ids = {o["id"] for o in options.get("concession", [])}
        valid_senator_ids = {o["id"] for o in options.get("senator", [])}

        concession = parameters.get("concession")
        senator = parameters.get("senator")

        if concession is None:
            errors.append("Concession is required")
        elif concession not in valid_concession_ids:
            errors.append("Invalid concession selected")

        if senator is None:
            errors.append("Senator is required")
        elif senator not in valid_senator_ids:
            errors.append("Invalid senator selected")

        if concession and senator:
            senator_obj = next(
                (s for s in projection.senators if s.id == senator), None
            )
            if senator_obj:
                description = f"Award the {concession} concession to {senator_obj.display_name}"
                if projection.game.has_defeated_proposal(description):
                    errors.append("This proposal was previously rejected.")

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
