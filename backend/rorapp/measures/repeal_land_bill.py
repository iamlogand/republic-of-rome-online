from typing import List, Tuple

import rorapp.measures.meta.measure_available_reasons as R
import rorapp.measures.meta.measure_validate_reasons as V
from rorapp.game_state.game_state_projection import GameStateProjection
from rorapp.helpers.cold.proposal_available import (
    LAND_BILL_EFFECT,
    LAND_BILL_REPEAL_SPONSOR_POP_REQUIRED,
    LAND_BILL_TYPES,
)
from rorapp.helpers.hot.active_motion import has_unavailable_proposal
from rorapp.helpers.hot.game_data import load_land_bills
from rorapp.helpers.hot.senator_options import get_senator_options_with_availability
from rorapp.measures.helpers.cold.proposal_available import (
    land_bill_repeal_proposal_available,
)
from rorapp.measures.meta.base import MeasureBase, ParameterSchema
from rorapp.models import Game, Measure, Motion, Senator

_LAND_BILLS = load_land_bills()


class RepealLandBillMeasure(MeasureBase):
    class PARAMETER_SCHEMA(ParameterSchema):
        bill_type: str | None = None
        sponsor: int | None = None

    @classmethod
    def _repealable_bill_types(cls, projection: GameStateProjection) -> List[str]:
        game = projection.game
        return [
            bill_type
            for bill_type, effect, _ in LAND_BILL_TYPES
            if bill_type != "I"
            and game.count_effect(effect) > 0
            and not has_unavailable_proposal(
                projection.motions, game.turn, Measure.Type.REPEAL_LAND_BILL, {"bill_type": bill_type}
            )
        ]

    @classmethod
    def _sponsor_options(cls, projection: GameStateProjection) -> list:
        bill_types = cls._repealable_bill_types(projection)
        min_pops = [
            LAND_BILL_REPEAL_SPONSOR_POP_REQUIRED.get(bt, 0) for bt in bill_types
        ]
        min_pop_all = max(min_pops) if min_pops else 0

        def ineligibility_reasons(s):
            reasons = []
            if s.location != "Rome":
                reasons.append(R.NOT_IN_ROME)
            elif bill_types and s.popularity < min_pop_all:
                # Ineligible for all repealable types — give the specific reason
                reasons.append(R.needs_popularity(min_pop_all))
            return reasons

        return get_senator_options_with_availability(
            projection.senators, ineligibility_reasons
        )

    @classmethod
    def is_available(cls, projection: GameStateProjection) -> Tuple[bool, List[str]]:
        reasons = []
        if projection.game.sub_phase != Game.SubPhase.OTHER_BUSINESS:
            reasons.append(R.ONLY_OTHER_BUSINESS)
        if not land_bill_repeal_proposal_available(projection):
            reasons.append(R.NO_LAND_BILLS_TO_REPEAL)
        return len(reasons) == 0, reasons

    @classmethod
    def get_options(cls, projection: GameStateProjection) -> dict:
        game = projection.game
        bill_type_options = []
        for bill_type, effect, _ in LAND_BILL_TYPES:
            reasons = []
            if bill_type == "I":
                reasons.append(R.TYPE_I_CANNOT_BE_REPEALED)
            if game.count_effect(effect) == 0:
                reasons.append(R.NOT_CURRENTLY_IN_EFFECT)
            if has_unavailable_proposal(
                projection.motions, game.turn, Measure.Type.REPEAL_LAND_BILL, {"bill_type": bill_type}
            ):
                reasons.append(R.ALREADY_PROPOSED_THIS_TURN)
            bill_type_options.append({
                "id": bill_type,
                "name": f"Type {bill_type}",
                "sponsor_popularity_required": LAND_BILL_REPEAL_SPONSOR_POP_REQUIRED.get(bill_type, 0),
                "available": len(reasons) == 0,
                "reasons": reasons,
            })

        return {
            "bill_type": bill_type_options,
            "sponsor": cls._sponsor_options(projection),
        }

    @classmethod
    def sanitize(cls, options: dict, parameters: dict) -> dict:
        sanitized = dict(parameters)
        valid_bill_types = {o["id"] for o in options.get("bill_type", []) if o.get("available", True)}
        valid_sponsor_ids = {o["id"] for o in options.get("sponsor", []) if o.get("available", True)}

        if sanitized.get("bill_type") not in valid_bill_types:
            sanitized["bill_type"] = None
        if sanitized.get("sponsor") not in valid_sponsor_ids:
            sanitized["sponsor"] = None
        return sanitized

    @classmethod
    def validate(cls, projection: GameStateProjection, parameters: dict) -> List[str]:
        errors = []
        options = cls.get_options(projection)
        valid_bill_types = {o["id"] for o in options.get("bill_type", []) if o.get("available", True)}
        valid_sponsor_ids = {o["id"] for o in options.get("sponsor", []) if o.get("available", True)}

        # A land bill remains on the floor if a named sponsor dies during voting.
        motion = projection.executing_motion
        if motion:
            valid_sponsor_ids.update(
                s.id
                for s in projection.senators
                if not s.alive
                and motion.has_senator_role(s.id, Motion.SenatorRole.NAMED_IN_PROPOSAL)
            )

        bill_type = parameters.get("bill_type")
        sponsor_id = parameters.get("sponsor")

        if bill_type is None:
            errors.append(V.LAND_BILL_TYPE_REQUIRED)
        elif bill_type not in valid_bill_types:
            errors.append(V.INVALID_LAND_BILL_TYPE)

        if sponsor_id is None:
            errors.append(V.SPONSOR_REQUIRED)
        elif sponsor_id not in valid_sponsor_ids:
            errors.append(V.INVALID_SPONSOR)
        elif bill_type:
            min_pop = LAND_BILL_REPEAL_SPONSOR_POP_REQUIRED.get(bill_type, 0)
            sponsor = next((s for s in projection.senators if s.id == sponsor_id), None)
            if sponsor and sponsor.alive and sponsor.popularity < min_pop:
                errors.append(V.sponsor_needs_popularity(min_pop, bill_type))

        return errors

    @classmethod
    def get_description(cls, game_id: int, parameters: dict) -> str:
        bill_type = parameters["bill_type"]
        sponsor = Senator.objects.get(game_id=game_id, id=parameters["sponsor"])
        return f"Repeal Type {bill_type} Land Bill sponsored by {sponsor.display_name}"

    @classmethod
    def get_named_senator_ids(cls, parameters: dict) -> List[int]:
        ids = []
        if parameters.get("sponsor"):
            ids.append(parameters["sponsor"])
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

        if not bill_type:
            return

        bill = _LAND_BILLS[bill_type]

        # Apply unrest change
        unrest_change = projection.game.change_unrest(bill["repeal_unrest_change"])
        if unrest_change > 0:
            projection.log_messages.append(
                f"Repeal of the Land Bill increased Unrest by {unrest_change}."
            )
        else:
            projection.log_messages.append(
                "Repeal of the Land Bill had no effect on Unrest."
            )

        # Apply sponsor popularity loss
        sponsor = next((s for s in projection.senators if s.id == sponsor_id), None)
        if sponsor and sponsor.alive:
            sponsor_pop_loss = bill["repeal_sponsor_popularity_loss"]
            pop_change = sponsor.change_popularity(-sponsor_pop_loss)
            if pop_change != 0:
                projection.log_messages.append(
                    f"{sponsor.display_name} lost {abs(pop_change)} Popularity for sponsoring the Land Bill repeal."
                )

        # Remove land bill marker
        projection.game.decrement_effect(LAND_BILL_EFFECT[bill_type])
