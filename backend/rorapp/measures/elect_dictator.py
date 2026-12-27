from typing import List, Tuple

from rorapp.game_state.game_state_projection import GameStateProjection
from rorapp.helpers.hot.measure import canonical_parameters
from rorapp.helpers.hot.dictator_candidates import get_eligible_dictator_candidates
from rorapp.measures.helpers.hot.dictator_candidates import get_dictator_candidates_with_availability
from rorapp.helpers.cold.proposal_available import dictator_election_proposal_available
from rorapp.measures.meta.base import MeasureBase, ParameterSchema
import rorapp.measures.meta.measure_available_reasons as R
import rorapp.measures.meta.measure_validate_reasons as V
from rorapp.measures.helpers.hot.hrao import recompute_hrao
from rorapp.models import Game, Senator


class ElectDictatorMeasure(MeasureBase):

    class PARAMETER_SCHEMA(ParameterSchema):
        senator: int | None = None

    @classmethod
    def is_available(cls, projection: GameStateProjection) -> Tuple[bool, List[str]]:
        reasons = []
        if projection.game.sub_phase != Game.SubPhase.DICTATOR_ELECTION:
            reasons.append(R.ONLY_DICTATOR_ELECTION)
        if not dictator_election_proposal_available(projection):
            reasons.append(R.DICTATOR_ELECTION_NOT_AVAILABLE)
        if any(
            s.has_status_item(Senator.StatusItem.UNANIMOUSLY_DEFEATED)
            for s in projection.senators
        ):
            reasons.append(R.SENATOR_UNANIMOUSLY_DEFEATED)
        options = cls.get_options(projection)
        available_options = [o for o in options["senator"] if o.get("available", True)]
        if not available_options:
            reasons.append(R.NO_ELIGIBLE_DICTATOR_CANDIDATES)
        return len(reasons) == 0, reasons

    @classmethod
    def get_options(cls, projection: GameStateProjection) -> dict:
        from rorapp.models import Measure
        defeated_senator_ids = set()
        for m in projection.defeated_measures:
            if m.type == Measure.Type.ELECT_DICTATOR:
                sid = canonical_parameters(m).get("senator")
                if sid is not None:
                    defeated_senator_ids.add(sid)
        return {
            "senator": get_dictator_candidates_with_availability(
                projection.senators, defeated_senator_ids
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
            errors.append(V.DICTATOR_CANDIDATE_REQUIRED)
        elif senator not in valid_ids:
            errors.append(V.INVALID_DICTATOR_CANDIDATE)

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
                    f"{new_hrao.display_name} of {hrao_faction.display_name} became HRAO."
                )

        projection.game.sub_phase = projection.game.SubPhase.MASTER_OF_HORSE_APPOINTMENT
