from typing import List, Tuple

from rorapp.game_state.game_state_projection import GameStateProjection
from rorapp.helpers.dictator_candidates import get_eligible_dictator_candidates
from rorapp.helpers.proposal_available import dictator_election_proposal_available
from rorapp.measures.meta.measure_base import MeasureBase, ParameterSchema
from rorapp.measures.meta.projection_helpers import recompute_hrao
from rorapp.models import Game, Senator


class ElectDictatorMeasure(MeasureBase):

    class parameter_schema(ParameterSchema):
        senator: int | None = None

    @classmethod
    def is_available(cls, projection: GameStateProjection) -> Tuple[bool, List[str]]:
        reasons = []
        if projection.game.sub_phase != Game.SubPhase.DICTATOR_ELECTION:
            reasons.append("Only available during dictator election")
        if not dictator_election_proposal_available(projection):
            reasons.append("Dictator election is not available")
        if any(
            s.has_status_item(Senator.StatusItem.UNANIMOUSLY_DEFEATED)
            for s in projection.senators
        ):
            reasons.append("A senator was unanimously defeated")
        options = cls.get_options(projection)
        if not options["senator"]:
            reasons.append("No eligible dictator candidates")
        return len(reasons) == 0, reasons

    @classmethod
    def get_options(cls, projection: GameStateProjection) -> dict:
        all_candidates = get_eligible_dictator_candidates(projection.senators)
        defeated_names = {
            p[len("Elect Dictator ") :]
            for p in projection.game.defeated_proposals
            if p.startswith("Elect Dictator ")
        }
        candidates = sorted(
            [s for s in all_candidates if s.display_name not in defeated_names],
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
            errors.append("Dictator candidate is required")
        elif senator not in valid_ids:
            errors.append("Invalid dictator candidate selected")

        return errors

    @classmethod
    def get_description(cls, game_id: int, parameters: dict) -> str:
        senator = Senator.objects.get(game_id=game_id, id=parameters["senator"])
        return f"Elect Dictator {senator.display_name}"

    @classmethod
    def get_named_senator_ids(cls, parameters: dict) -> List[int]:
        ids = []
        if parameters.get("senator"):
            ids.append(parameters["senator"])
        return ids

    @classmethod
    def project(cls, projection: GameStateProjection, parameters: dict) -> None:
        senator_id = parameters.get("senator")
        dictator = next(
            (s for s in projection.senators if s.id == senator_id), None
        )
        if not dictator:
            return

        # Remove presiding magistrate from all senators
        for s in projection.senators:
            if s.has_title(Senator.Title.PRESIDING_MAGISTRATE):
                s.remove_title(Senator.Title.PRESIDING_MAGISTRATE)

        # Appoint dictator
        dictator.add_title(Senator.Title.DICTATOR)
        dictator.add_title(Senator.Title.PRESIDING_MAGISTRATE)
        dictator.influence += 7

        faction = next(
            (f for f in projection.factions if f.id == dictator.faction_id), None
        )
        if faction:
            projection.log_messages.append(
                f"{dictator.display_name} of {faction.display_name} was appointed Dictator. He gained 7 influence."
            )

        recompute_hrao(projection)

        new_hrao = next(
            (s for s in projection.senators if s.has_title(Senator.Title.HRAO)),
            None,
        )
        if new_hrao:
            hrao_faction = next(
                (f for f in projection.factions if f.id == new_hrao.faction_id),
                None,
            )
            if hrao_faction:
                projection.log_messages.append(
                    f"{new_hrao.display_name} of {hrao_faction.display_name} became HRAO and presiding magistrate."
                )

        projection.game.sub_phase = projection.game.SubPhase.MASTER_OF_HORSE_APPOINTMENT
        projection.game.clear_senate_sub_phase_proposals()
