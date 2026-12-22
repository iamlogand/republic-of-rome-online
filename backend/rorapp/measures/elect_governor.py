from typing import List, Tuple

from rorapp.game_state.game_state_projection import GameStateProjection
from rorapp.helpers.active_motion import get_defeated_proposals
from rorapp.helpers.governor_election import (
    format_governor_proposal,
    governor_candidates,
    holds_major_office,
    is_defeated_governor_pairing,
    is_sole_candidate,
    nominatable_provinces,
    remaining_candidates,
    requires_consent,
    vacant_provinces,
)
from rorapp.helpers.proposal_available import governor_election_proposal_available
from rorapp.helpers.senator_options import get_senator_options_with_availability
from rorapp.helpers.text import format_list
from rorapp.measures.meta.measure_base import MeasureBase, ParameterSchema
import rorapp.measures.meta.measure_available_reasons as R
import rorapp.measures.meta.measure_validate_reasons as V
from rorapp.measures.meta.projection_helpers import (
    close_senate_for_departure,
    recompute_hrao,
)
from rorapp.models import Game, Log, Motion, Province, Senator


class ElectGovernorMeasure(MeasureBase):

    class parameter_schema(ParameterSchema):
        pairings: list | None = None

    @classmethod
    def is_available(cls, projection: GameStateProjection) -> Tuple[bool, List[str]]:
        reasons = []
        if projection.game.sub_phase != Game.SubPhase.GOVERNOR_ELECTIONS:
            reasons.append(R.ONLY_GOVERNOR_ELECTION)
        if not governor_election_proposal_available(projection):
            reasons.append(R.NO_PROVINCES_FOR_GOVERNOR)
        if any(
            s.has_status_item(Senator.StatusItem.UNANIMOUSLY_DEFEATED)
            for s in projection.senators
        ):
            reasons.append(R.SENATOR_UNANIMOUSLY_DEFEATED)
        return len(reasons) == 0, reasons

    @classmethod
    def _unaligned_without_consent(
        cls, senator: Senator, province, candidates, defeated_proposals
    ) -> bool:
        # An unaligned senator has no player to consent on his behalf (1.09.51)
        return senator.faction_id is None and requires_consent(
            senator, province, candidates, defeated_proposals
        )

    @classmethod
    def get_options(cls, projection: GameStateProjection) -> dict:
        candidates = governor_candidates(projection.senators)
        nominatable = nominatable_provinces(
            projection.provinces,
            candidates,
            projection.defeated_proposals,
        )
        nominatable_ids = {p.id for p in nominatable}
        vacant = vacant_provinces(projection.provinces)

        province_options = []
        for p in sorted(projection.provinces, key=lambda p: p.name):
            if p.id in nominatable_ids:
                province_options.append({"id": p.id, "available": True, "reasons": []})
            else:
                reasons = []
                if p.governor_id is not None:
                    if p.recently_elected:
                        reasons.append(R.GOVERNOR_RECENTLY_ELECTED)
                    elif not remaining_candidates(p, candidates, projection.defeated_proposals):
                        reasons.append(R.ALL_CANDIDATES_DEFEATED)
                else:
                    remaining = remaining_candidates(p, candidates, projection.defeated_proposals)
                    if not remaining:
                        reasons.append(R.ALL_CANDIDATES_DEFEATED)
                    elif is_sole_candidate(p, vacant, candidates, projection.defeated_proposals):
                        reasons.append(R.SOLE_CANDIDATE_AUTO_ASSIGNED)
                if not reasons:
                    reasons.append(R.NOT_AVAILABLE_FOR_ELECTION)
                province_options.append({"id": p.id, "available": False, "reasons": reasons})

        def ineligibility(s):
            reasons = []
            if s.location != "Rome":
                reasons.append(R.NOT_IN_ROME)
            if holds_major_office(s):
                reasons.append(R.HOLDS_MAJOR_OFFICE)
            if s.has_status_item(Senator.StatusItem.NAMED_IN_PROPOSAL):
                reasons.append(R.ALREADY_NAMED_IN_PROPOSAL)
            if not reasons and any(
                cls._unaligned_without_consent(
                    s, p, candidates, projection.defeated_proposals
                )
                for p in provinces
            ):
                reasons.append(R.UNALIGNED_CANNOT_CONSENT)
            return reasons

        senator_options = get_senator_options_with_availability(
            projection.senators, ineligibility
        )

        return {
            "province": province_options,
            "senator": senator_options,
        }

    @classmethod
    def sanitize(cls, options: dict, parameters: dict) -> dict:
        sanitized = dict(parameters)
        valid_province_ids = {o["id"] for o in options.get("province", []) if o.get("available", True)}
        valid_senator_ids = {o["id"] for o in options.get("senator", []) if o.get("available", True)}

        pairings = sanitized.get("pairings") or []
        sanitized_pairings = []
        for pairing in pairings:
            province_id = pairing.get("province")
            senator_id = pairing.get("senator")
            if province_id in valid_province_ids and senator_id in valid_senator_ids:
                sanitized_pairings.append(pairing)
        sanitized["pairings"] = sanitized_pairings if sanitized_pairings else None
        return sanitized

    @classmethod
    def validate(cls, projection: GameStateProjection, parameters: dict) -> List[str]:
        errors = []
        options = cls.get_options(projection)
        valid_province_ids = {o["id"] for o in options.get("province", []) if o.get("available", True)}
        valid_senator_ids = {o["id"] for o in options.get("senator", []) if o.get("available", True)}

        pairings = parameters.get("pairings") or []
        if not pairings:
            errors.append(V.PROVINCE_GOVERNOR_PAIRING_REQUIRED)
            return errors

        candidates = governor_candidates(projection.senators)
        seen_senator_ids = set()

        for pairing in pairings:
            province_id = pairing.get("province")
            senator_id = pairing.get("senator")

            if province_id is None:
                errors.append(V.PROVINCE_REQUIRED)
                continue
            if province_id not in valid_province_ids:
                errors.append(V.INVALID_PROVINCE)
                continue

            if senator_id is None:
                province = next(
                    (p for p in projection.provinces if p.id == province_id), None
                )
                province_name = province.name if province else "province"
                errors.append(V.governor_candidate_required(province_name))
                continue
            if senator_id not in valid_senator_ids:
                errors.append(V.INVALID_GOVERNOR_CANDIDATE)
                continue

            # Same senator can't govern two provinces
            if senator_id in seen_senator_ids:
                senator = next(
                    (s for s in projection.senators if s.id == senator_id), None
                )
                name = senator.display_name if senator else "Senator"
                errors.append(V.cannot_govern_two_provinces(name))
                continue
            seen_senator_ids.add(senator_id)

            province = next(
                (p for p in projection.provinces if p.id == province_id), None
            )
            senator = next(
                (s for s in projection.senators if s.id == senator_id), None
            )
            if province and senator:
                if is_defeated_governor_pairing(
                    province.id, senator.id, projection.defeated_proposals
                ):
                    errors.append(V.GOVERNOR_PROVINCE_PREVIOUSLY_REJECTED)

                remaining = remaining_candidates(
                    province, candidates, projection.defeated_proposals
                )
                if senator not in remaining:
                    errors.append(V.SENATOR_NOT_ELIGIBLE_FOR_PROVINCE)

        return errors

    @classmethod
    def get_description(cls, game_id: int, parameters: dict) -> str:
        pairings = parameters.get("pairings") or []
        province_senator_pairs = []
        for pairing in pairings:
            province = Province.objects.get(
                game_id=game_id, id=pairing["province"]
            )
            senator = Senator.objects.get(
                game_id=game_id, id=pairing["senator"]
            )
            province_senator_pairs.append((province, senator))
        return format_governor_proposal(province_senator_pairs)

    @classmethod
    def get_named_senator_ids(cls, parameters: dict) -> List[int]:
        pairings = parameters.get("pairings") or []
        return [p["senator"] for p in pairings if p.get("senator")]

    @classmethod
    def prepare_for_voting(
        cls, game: Game, motion: Motion, parameters: dict
    ) -> None:
        pairings = parameters.get("pairings") or []
        if not pairings:
            return

        senators = list(Senator.objects.filter(game=game, alive=True))
        candidates = governor_candidates(senators)
        consenting = []

        for pairing in pairings:
            province_id = pairing.get("province")
            senator_id = pairing.get("senator")
            if not province_id or not senator_id:
                continue

            province = Province.objects.get(game=game, id=province_id)
            senator = next((s for s in senators if s.id == senator_id), None)
            if not senator:
                continue

            if requires_consent(
                senator, province, candidates, get_defeated_proposals(game)
            ):
                senator.add_status_item(Senator.StatusItem.CONSENT_REQUIRED)
                senator.save()

                motion.add_senator_role(
                    senator.id, Motion.SenatorRole.CONSENT_REQUIRED
                )
                consenting.append(senator.display_name)

        if consenting:
            motion.save(update_fields=["senator_roles"])
            last_log = Log.objects.filter(game=game).order_by("-id").first()
            if last_log:
                last_log.text += (
                    f" {format_list(consenting)} must consent to govern again this turn."
                )
                last_log.save()

    @classmethod
    def project(cls, projection: GameStateProjection, parameters: dict) -> None:
        pairings = parameters.get("pairings") or []
        any_recalled = False

        for pairing in pairings:
            province_id = pairing.get("province")
            senator_id = pairing.get("senator")

            province = next(
                (p for p in projection.provinces if p.id == province_id), None
            )
            senator = next(
                (s for s in projection.senators if s.id == senator_id), None
            )
            if not province or not senator:
                continue

            # Recall sitting governor if replacing
            recalled = None
            if province.governor_id is not None:
                recalled = next(
                    (
                        s
                        for s in projection.senators
                        if s.id == province.governor_id
                    ),
                    None,
                )
                if recalled:
                    recalled.location = "Rome"
                    recalled.add_status_item(
                        Senator.StatusItem.RETURNED_GOVERNOR
                    )
                    province.governor_id = None
                    province.term = None
                    province.recently_elected = False
                    any_recalled = True

            # Assign new governor
            province.governor_id = senator.id
            province.term = 3
            province.recently_elected = True

            senator.location = province.name
            senator.remove_status_item(Senator.StatusItem.NAMED_IN_PROPOSAL)
            senator.remove_status_item(Senator.StatusItem.RETURNED_GOVERNOR)

            projection.log_messages.append(
                f"{senator.display_name} was elected governor of {province.name} and left Rome."
            )
            if recalled:
                projection.log_messages.append(
                    f"{recalled.display_name} was recalled from {province.name} and returned to Rome."
                )

            # Handle HRAO/PM departure
            was_hrao = senator.has_title(Senator.Title.HRAO)
            senator.remove_title(Senator.Title.HRAO)

            if senator.has_title(Senator.Title.PRESIDING_MAGISTRATE):
                close_senate_for_departure(projection, senator)
            elif was_hrao:
                recompute_hrao(projection)

        # Recompute HRAO if any governor was recalled but senate didn't close
        if any_recalled:
            recompute_hrao(projection)
