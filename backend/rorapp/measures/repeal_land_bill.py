from typing import List, Tuple

from rorapp.game_state.game_state_projection import GameStateProjection
from rorapp.helpers.game_data import load_land_bills
from rorapp.helpers.proposal_available import (
    LAND_BILL_EFFECT,
    LAND_BILL_REPEAL_SPONSOR_POP_REQUIRED,
    LAND_BILL_TYPES,
    land_bill_repeal_proposal_available,
)
from rorapp.measures.meta.measure_base import MeasureBase, ParameterSchema
from rorapp.models import Game, Motion, Senator

_LAND_BILLS = load_land_bills()


class RepealLandBillMeasure(MeasureBase):

    class parameter_schema(ParameterSchema):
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
            and not game.has_unavailable_proposal(f"repeal type {bill_type} land bill")
        ]

    @classmethod
    def _eligible_sponsors(
        cls, projection: GameStateProjection, bill_type: str
    ) -> list:
        min_pop = LAND_BILL_REPEAL_SPONSOR_POP_REQUIRED.get(bill_type, 0)
        return sorted(
            [
                s
                for s in projection.senators
                if s.faction_id
                and s.alive
                and s.location == "Rome"
                and s.popularity >= min_pop
            ],
            key=lambda s: s.family_name,
        )

    @classmethod
    def is_available(cls, projection: GameStateProjection) -> Tuple[bool, List[str]]:
        reasons = []
        if projection.game.sub_phase != Game.SubPhase.OTHER_BUSINESS:
            reasons.append("Only available during other business")
        if not land_bill_repeal_proposal_available(projection):
            reasons.append("No land bills available to repeal")
        return len(reasons) == 0, reasons

    @classmethod
    def get_options(cls, projection: GameStateProjection) -> dict:
        bill_types = cls._repealable_bill_types(projection)
        # Collect all sponsors eligible for any repealable type
        all_sponsors: dict[int, dict] = {}
        for bt in bill_types:
            for s in cls._eligible_sponsors(projection, bt):
                all_sponsors[s.id] = {"id": s.id, "object_class": "senator"}

        return {
            "bill_type": [
                {
                    "id": bt,
                    "name": f"Type {bt}",
                    "sponsor_popularity_required": LAND_BILL_REPEAL_SPONSOR_POP_REQUIRED.get(bt, 0),
                }
                for bt in bill_types
            ],
            "sponsor": list(all_sponsors.values()),
        }

    @classmethod
    def sanitize(cls, options: dict, parameters: dict) -> dict:
        sanitized = dict(parameters)
        valid_bill_types = {o["id"] for o in options.get("bill_type", [])}
        valid_sponsor_ids = {o["id"] for o in options.get("sponsor", [])}

        if sanitized.get("bill_type") not in valid_bill_types:
            sanitized["bill_type"] = None
        if sanitized.get("sponsor") not in valid_sponsor_ids:
            sanitized["sponsor"] = None
        return sanitized

    @classmethod
    def validate(cls, projection: GameStateProjection, parameters: dict) -> List[str]:
        errors = []
        options = cls.get_options(projection)
        valid_bill_types = {o["id"] for o in options.get("bill_type", [])}

        bill_type = parameters.get("bill_type")
        sponsor_id = parameters.get("sponsor")

        if bill_type is None:
            errors.append("Land bill type is required")
        elif bill_type not in valid_bill_types:
            errors.append("Invalid land bill type selected")

        if sponsor_id is None:
            errors.append("Sponsor is required")
        else:
            sponsor = next(
                (s for s in projection.senators if s.id == sponsor_id), None
            )
            if not sponsor or not sponsor.faction_id or not sponsor.alive or sponsor.location != "Rome":
                errors.append("Invalid sponsor selected")
            elif bill_type:
                min_pop = LAND_BILL_REPEAL_SPONSOR_POP_REQUIRED.get(bill_type, 0)
                if sponsor.popularity < min_pop:
                    errors.append(
                        f"Sponsor requires at least {min_pop} popularity to repeal a type {bill_type} land bill"
                    )

        if bill_type and sponsor_id and not errors:
            sponsor = next(
                (s for s in projection.senators if s.id == sponsor_id), None
            )
            if sponsor:
                description = (
                    f"Repeal type {bill_type} land bill sponsored by "
                    f"{sponsor.display_name}"
                )
                if projection.game.has_defeated_proposal(description):
                    errors.append("This proposal was previously rejected.")

        return errors

    @classmethod
    def get_description(cls, game_id: int, parameters: dict) -> str:
        bill_type = parameters["bill_type"]
        sponsor = Senator.objects.get(game_id=game_id, id=parameters["sponsor"])
        return f"Repeal type {bill_type} land bill sponsored by {sponsor.display_name}"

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
        bill_type = parameters.get("bill_type")
        if not bill_type:
            return
        # Mark this repeal type as unavailable regardless of vote outcome
        game.add_unavailable_proposal(f"repeal type {bill_type} land bill")
        game.save()

    @classmethod
    def project(cls, projection: GameStateProjection, parameters: dict) -> None:
        bill_type = parameters.get("bill_type")
        sponsor_id = parameters.get("sponsor")

        if not bill_type:
            return

        bill = _LAND_BILLS[bill_type]

        # Apply unrest change
        unrest_change = projection.game.change_unrest(bill["repeal_unrest_change"])
        projection.log_messages.append(
            f"Repeal of the land bill increased unrest by {unrest_change}."
        )

        # Apply sponsor popularity loss
        sponsor = next(
            (s for s in projection.senators if s.id == sponsor_id), None
        )
        if sponsor:
            sponsor_pop_loss = bill["repeal_sponsor_popularity_loss"]
            pop_change = sponsor.change_popularity(-sponsor_pop_loss)
            if pop_change != 0:
                projection.log_messages.append(
                    f"{sponsor.display_name} lost {abs(pop_change)} popularity for sponsoring the land bill repeal."
                )

        # Remove land bill marker
        projection.game.decrement_effect(LAND_BILL_EFFECT[bill_type])
