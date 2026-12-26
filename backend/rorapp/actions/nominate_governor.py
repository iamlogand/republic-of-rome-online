from typing import Any, Dict, List, Optional

from rorapp.actions.meta.base import ActionBase, ExecutionResult
from rorapp.classes.random_resolver import RandomResolver
from rorapp.game_state.game_state_snapshot import GameStateSnapshot
from rorapp.helpers.cold.active_motion import get_defeated_measures, has_defeated_measure
from rorapp.helpers.hot.governor_election import (
    format_governor_proposal,
    governor_candidates,
    is_defeated_governor_pairing,
    nominatable_provinces,
    remaining_candidates,
    requires_consent,
)
from rorapp.helpers.cold.proposal_available import governor_election_proposal_available
from rorapp.helpers.cold.senate_proposal import log_proposal
from rorapp.actions.helpers.cold.senate_proposal import faction_can_propose
from rorapp.actions.helpers.hot.senate_proposal import senate_open_for_proposals
from rorapp.actions.helpers.hot.senator_options import senator_option
from rorapp.actions.helpers.cold.create_voting_motion import create_voting_motion
from rorapp.models import AvailableAction, Faction, Game, Measure, Motion, Province, Senator


class NominateGovernorAction(ActionBase):
    NAME = "Nominate governor"
    POSITION = 0

    @classmethod
    def is_allowed(
        cls, game_state: GameStateSnapshot, faction_id: int
    ) -> Optional[Faction]:
        faction = game_state.get_faction(faction_id)
        if (
            faction
            and senate_open_for_proposals(
                game_state,
                Game.SubPhase.GOVERNOR_ELECTIONS,
                Game.SubPhase.OTHER_BUSINESS,
            )
            and governor_election_proposal_available(game_state)
            and faction_can_propose(game_state, faction)
        ):
            return faction
        return None

    @classmethod
    def _governor_options(
        cls,
        province: Province,
        candidates: List[Senator],
        defeated_measures: List[Measure],
    ) -> List[dict]:
        return [
            senator_option(senator)
            for senator in candidates
            if not is_defeated_governor_pairing(
                province.id, senator.id, defeated_measures
            )
            and not cls._unaligned_without_consent(
                senator, province, candidates, defeated_measures
            )
        ]

    @classmethod
    def _unaligned_without_consent(
        cls,
        senator: Senator,
        province: Province,
        candidates: List[Senator],
        defeated_measures: List[Measure],
    ) -> bool:
        # An unaligned senator has no player to consent on his behalf (1.09.51)
        return senator.faction_id is None and requires_consent(
            senator, province, candidates, defeated_measures
        )

    @classmethod
    def get_schema(
        cls, snapshot: GameStateSnapshot, faction: Faction
    ) -> List[AvailableAction]:
        defeated_measures = snapshot.defeated_measures
        candidates = governor_candidates(snapshot.senators)
        contested = nominatable_provinces(
            snapshot.provinces, candidates, defeated_measures
        )
        if not contested:
            return []

        field_descriptors: List[dict] = [
            {
                "type": "select",
                "name": "Province",
                "options": [
                    {
                        "value": province.id,
                        "object_class": "province",
                        "id": province.id,
                    }
                    for province in contested
                ],
            },
            {
                "type": "select",
                "name": "Governor",
                "group_by": "faction",
                "options": cls._governor_options(
                    contested[0], candidates, defeated_measures
                ),
            },
        ]

        return [
            AvailableAction(
                game=snapshot.game,
                faction=faction,
                base_name=cls.NAME,
                position=cls.POSITION,
                field_descriptors=field_descriptors,
            )
        ]

    @classmethod
    def _pairing_error(
        cls,
        province: Province,
        senator: Senator,
        nominatable: List[Province],
        candidates: List[Senator],
        defeated_measures,
    ) -> Optional[str]:
        if province.id not in {p.id for p in nominatable}:
            return f"{province.name} is not open to a vote."
        eligible = remaining_candidates(province, candidates, defeated_measures)
        if senator.id not in {s.id for s in eligible}:
            return f"{senator.display_name} is not eligible for {province.name}."
        if cls._unaligned_without_consent(
            senator, province, candidates, defeated_measures
        ):
            return f"{senator.display_name} cannot consent to govern again this turn."
        return None


    @classmethod
    def execute(
        cls,
        game_id: int,
        faction_id: int,
        snapshot: GameStateSnapshot,
        selection: Dict[str, Any],
        random_resolver: RandomResolver,
    ) -> ExecutionResult:
        game = Game.objects.get(id=game_id)
        faction = Faction.objects.get(game=game_id, id=faction_id)
        senators = list(Senator.objects.filter(game_id=game_id, alive=True))
        candidates = governor_candidates(senators)
        defeated_measures = get_defeated_measures(game)
        nominatable = nominatable_provinces(
            list(Province.objects.filter(game_id=game_id)),
            candidates,
            defeated_measures,
        )
        nominatable_by_id = {province.id: province for province in nominatable}

        if "Province" not in selection:
            return ExecutionResult(False, "Select a province.")

        try:
            province = nominatable_by_id[int(selection["Province"])]
        except (KeyError, TypeError, ValueError):
            return ExecutionResult(False, "Invalid province selection.")

        senator = next(
            (s for s in senators if str(s.id) == str(selection.get("Governor"))), None
        )
        if senator is None:
            return ExecutionResult(False, f"Select a governor for {province.name}.")

        error = cls._pairing_error(
            province, senator, nominatable, candidates, defeated_measures
        )
        if error:
            return ExecutionResult(False, error)

        measure_params = {"province": province.id, "senator": senator.id}
        if has_defeated_measure(get_defeated_measures(game), Measure.Type.ELECT_GOVERNOR, measure_params):
            return ExecutionResult(False, "This proposal was previously rejected.")

        motion = create_voting_motion(
            game, faction, Measure.Type.ELECT_GOVERNOR, measure_params,
            format_governor_proposal(province, senator),
            named_senators=[senator],
        )

        note = ""
        if requires_consent(senator, province, candidates, defeated_measures):
            motion.add_senator_role(senator.id, Motion.SenatorRole.CONSENT_REQUIRED)
            senator.add_status_item(Senator.StatusItem.CONSENT_REQUIRED)
            senator.save()
            motion.save(update_fields=["senator_roles"])
            note = f" {senator.display_name} must consent to govern again this turn."

        log_proposal(game.id, faction, game, note=note)
        return ExecutionResult(True)
