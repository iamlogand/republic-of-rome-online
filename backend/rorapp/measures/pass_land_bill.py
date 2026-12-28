from typing import List, Tuple

import rorapp.measures.meta.measure_available_reasons as R
import rorapp.measures.meta.measure_validate_reasons as V
from rorapp.game_state.game_state_projection import GameStateProjection
from rorapp.helpers.cold.proposal_available import (
    LAND_BILL_EFFECT,
    LAND_BILL_TYPES,
    land_bill_proposal_available,
)
from rorapp.helpers.hot.active_motion import has_unavailable_proposal
from rorapp.helpers.hot.game_data import load_land_bills
from rorapp.helpers.hot.senator_options import get_senator_options_with_availability
from rorapp.measures.meta.base import MeasureBase, ParameterSchema
from rorapp.models import Game, Measure, Motion, Senator

_LAND_BILLS = load_land_bills()


class PassLandBillMeasure(MeasureBase):
    class PARAMETER_SCHEMA(ParameterSchema):
        bill_type: str | None = None
        sponsor: int | None = None
        cosponsor: int | None = None

    @classmethod
    def _available_bill_types(cls, projection: GameStateProjection) -> List[str]:
        game = projection.game
        available = []
        for bill_type, effect, max_count in LAND_BILL_TYPES:
            already_proposed = has_unavailable_proposal(
                projection.motions, game.turn, Measure.Type.PASS_LAND_BILL, {"bill_type": bill_type}
            )
            at_cap = game.count_effect(effect) >= max_count
            if not already_proposed and not at_cap:
                available.append(bill_type)
        return available

    @classmethod
    def _senator_options(cls, projection: GameStateProjection) -> list:
        return get_senator_options_with_availability(
            projection.senators,
            lambda s: [] if s.location == "Rome" else [R.NOT_IN_ROME],
        )

    @classmethod
    def is_available(cls, projection: GameStateProjection) -> Tuple[bool, List[str]]:
        reasons = []
        if projection.game.sub_phase != Game.SubPhase.OTHER_BUSINESS:
            reasons.append(R.ONLY_OTHER_BUSINESS)
        if not land_bill_proposal_available(projection):
            reasons.append(R.NO_LAND_BILL_TYPES_AVAILABLE)
        return len(reasons) == 0, reasons

    @classmethod
    def get_options(cls, projection: GameStateProjection) -> dict:
        game = projection.game
        bill_type_options = []
        for bill_type, effect, max_count in LAND_BILL_TYPES:
            reasons = []
            if game.count_effect(effect) >= max_count:
                reasons.append(R.MAXIMUM_ALREADY_IN_EFFECT)
            if has_unavailable_proposal(
                projection.motions, game.turn, Measure.Type.PASS_LAND_BILL, {"bill_type": bill_type}
            ):
                reasons.append(R.ALREADY_PROPOSED_THIS_TURN)
            bill_type_options.append({
                "id": bill_type,
                "name": f"Type {bill_type}",
                "available": len(reasons) == 0,
                "reasons": reasons,
            })

        senator_options = cls._senator_options(projection)
        return {
            "bill_type": bill_type_options,
            "sponsor": senator_options,
            "cosponsor": senator_options,
        }

    @classmethod
    def sanitize(cls, options: dict, parameters: dict) -> dict:
        sanitized = dict(parameters)
        valid_bill_types = {o["id"] for o in options.get("bill_type", []) if o.get("available", True)}
        valid_senator_ids = {o["id"] for o in options.get("sponsor", []) if o.get("available", True)}

        if sanitized.get("bill_type") not in valid_bill_types:
            sanitized["bill_type"] = None
        if sanitized.get("sponsor") not in valid_senator_ids:
            sanitized["sponsor"] = None
        if sanitized.get("cosponsor") not in valid_senator_ids:
            sanitized["cosponsor"] = None
        return sanitized

    @classmethod
    def validate(cls, projection: GameStateProjection, parameters: dict) -> List[str]:
        errors = []
        options = cls.get_options(projection)
        valid_bill_types = {
            o["id"] for o in options.get("bill_type", []) if o.get("available", True)
        }
        valid_senator_ids = {
            o["id"] for o in options.get("sponsor", []) if o.get("available", True)
        }

        # A land bill remains on the floor if a named sponsor dies during voting.
        motion = projection.executing_motion
        if motion:
            valid_senator_ids.update(
                s.id
                for s in projection.senators
                if not s.alive
                and motion.has_senator_role(s.id, Motion.SenatorRole.NAMED_IN_PROPOSAL)
            )

        bill_type = parameters.get("bill_type")
        sponsor = parameters.get("sponsor")
        cosponsor = parameters.get("cosponsor")

        if bill_type is None:
            errors.append(V.LAND_BILL_TYPE_REQUIRED)
        elif bill_type not in valid_bill_types:
            errors.append(V.INVALID_LAND_BILL_TYPE)

        if sponsor is None:
            errors.append(V.SPONSOR_REQUIRED)
        elif sponsor not in valid_senator_ids:
            errors.append(V.INVALID_SPONSOR)

        if cosponsor is None:
            errors.append(V.COSPONSOR_REQUIRED)
        elif cosponsor not in valid_senator_ids:
            errors.append(V.INVALID_COSPONSOR)

        if sponsor and cosponsor and sponsor == cosponsor:
            errors.append(V.SPONSOR_COSPONSOR_MUST_DIFFER)

        return errors

    @classmethod
    def get_description(cls, game_id: int, parameters: dict) -> str:
        bill_type = parameters["bill_type"]
        sponsor = Senator.objects.get(game_id=game_id, id=parameters["sponsor"])
        cosponsor = Senator.objects.get(game_id=game_id, id=parameters["cosponsor"])
        return (
            f"Pass type {bill_type} land bill sponsored by "
            f"{sponsor.display_name} and co-sponsored by {cosponsor.display_name}"
        )

    @classmethod
    def get_named_senator_ids(cls, parameters: dict) -> List[int]:
        ids = []
        if parameters.get("sponsor"):
            ids.append(parameters["sponsor"])
        if parameters.get("cosponsor"):
            ids.append(parameters["cosponsor"])
        return ids

    @classmethod
    def get_consent_senator_ids(
        cls, projection: GameStateProjection, parameters: dict, motion_owner_id: int
    ) -> List[int]:
        sponsor_id = parameters.get("sponsor")
        cosponsor_id = parameters.get("cosponsor")
        if not sponsor_id or not cosponsor_id:
            return []

        ids = []
        for senator_id in (sponsor_id, cosponsor_id):
            senator = next((s for s in projection.senators if s.id == senator_id), None)
            if senator and senator.faction_id != motion_owner_id:
                ids.append(senator.id)
        return ids

    @classmethod
    def prepare_for_voting(
        cls, game: Game, motion: Motion, parameters: dict
    ) -> None:
        pass

    @classmethod
    def project(cls, projection: GameStateProjection, parameters: dict) -> None:
        bill_type = parameters.get("bill_type")
        sponsor_id = parameters.get("sponsor")
        cosponsor_id = parameters.get("cosponsor")

        if not bill_type:
            return

        bill = _LAND_BILLS[bill_type]

        # Apply unrest change
        unrest_change = projection.game.change_unrest(bill["pass_unrest_change"])
        if unrest_change != 0:
            projection.log_messages.append(
                f"Passage of the land bill lowered unrest by {abs(unrest_change)}."
            )

        # Apply popularity changes
        popularity_changes = []
        for senator_id, pop_amount in (
            (sponsor_id, bill["pass_sponsor_popularity"]),
            (cosponsor_id, bill["pass_cosponsor_popularity"]),
        ):
            senator = next((s for s in projection.senators if s.id == senator_id), None)
            if senator and senator.alive:
                pop_change = senator.change_popularity(pop_amount)
                popularity_changes.append(
                    f"{senator.display_name} gained {pop_change} popularity"
                )

        if popularity_changes:
            projection.log_messages.append(
                " and ".join(popularity_changes) + " for sponsoring the land bill."
            )

        # Place land bill marker
        projection.game.add_effect(LAND_BILL_EFFECT[bill_type])
