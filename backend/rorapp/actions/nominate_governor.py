from typing import Any, Dict, List, Optional

from rorapp.actions.meta.action_base import ActionBase
from rorapp.actions.meta.execution_result import ExecutionResult
from rorapp.classes.faction_status_item import FactionStatusItem
from rorapp.classes.pending_decision_description import PendingDecisionDescription
from rorapp.classes.random_resolver import RandomResolver
from rorapp.game_state.game_state_live import GameStateLive
from rorapp.game_state.game_state_snapshot import GameStateSnapshot
from rorapp.helpers.active_motion import get_defeated_proposals, has_defeated_proposal
from rorapp.helpers.governor_election import (
    governor_candidates,
    is_defeated_governor_pairing,
    nominatable_provinces,
    remaining_candidates,
    requires_consent,
)
from rorapp.helpers.proposal_available import governor_election_proposal_available
from rorapp.helpers.senate_proposal import log_proposal, senate_open_for_proposals
from rorapp.models import AvailableAction, Faction, Game, Measure, Motion, Province, Senator


class NominateGovernorAction(ActionBase):
    NAME = "Nominate governor"
    POSITION = 0

    def is_allowed(
        self, game_state: GameStateLive | GameStateSnapshot, faction_id: int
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
            and not any(
                s.has_status_item(Senator.StatusItem.UNANIMOUSLY_DEFEATED)
                for s in game_state.senators
            )
            and (
                any(
                    s
                    for s in game_state.senators
                    if s.faction_id == faction.id
                    and s.has_title(Senator.Title.PRESIDING_MAGISTRATE)
                )
                and not any(
                    f
                    for f in game_state.factions
                    if f.id != faction.id
                    and f.has_status_item(FactionStatusItem.PLAYED_TRIBUNE)
                )
                or faction.has_status_item(FactionStatusItem.PLAYED_TRIBUNE)
            )
        ):
            return faction
        return None

    def _governor_options(
        self,
        province: Province,
        candidates: List[Senator],
        defeated_proposals: List[str],
    ) -> List[dict]:
        return [
            {"value": senator.id, "object_class": "senator", "id": senator.id}
            for senator in candidates
            if not is_defeated_governor_pairing(
                province.id, senator.id, defeated_proposals
            )
            and not self._unaligned_without_consent(
                senator, province, candidates, defeated_proposals
            )
        ]

    def _unaligned_without_consent(
        self,
        senator: Senator,
        province: Province,
        candidates: List[Senator],
        defeated_proposals: List[str],
    ) -> bool:
        # An unaligned senator has no player to consent on his behalf (1.09.51)
        return senator.faction_id is None and requires_consent(
            senator, province, candidates, defeated_proposals
        )

    def get_schema(
        self, snapshot: GameStateSnapshot, faction_id: int
    ) -> List[AvailableAction]:
        faction = self.is_allowed(snapshot, faction_id)
        if not faction:
            return []

        defeated_proposals = get_defeated_proposals(snapshot.game)
        candidates = governor_candidates(snapshot.senators)
        contested = nominatable_provinces(
            snapshot.provinces, candidates, defeated_proposals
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
                "options": self._governor_options(
                    contested[0], candidates, defeated_proposals
                ),
            },
        ]

        return [
            AvailableAction.objects.create(
                game=snapshot.game,
                faction=faction,
                base_name=self.NAME,
                position=self.POSITION,
                field_descriptors=field_descriptors,
            )
        ]

    def _pairing_error(
        self,
        province: Province,
        senator: Senator,
        nominatable: List[Province],
        candidates: List[Senator],
        defeated_proposals,
    ) -> Optional[str]:
        if province.id not in {p.id for p in nominatable}:
            return f"{province.name} is not open to a vote."
        eligible = remaining_candidates(province, candidates, defeated_proposals)
        if senator.id not in {s.id for s in eligible}:
            return f"{senator.display_name} is not eligible for {province.name}."
        if self._unaligned_without_consent(
            senator, province, candidates, defeated_proposals
        ):
            return f"{senator.display_name} cannot consent to govern again this turn."
        return None

    def get_pending_decision(
        self, snapshot: GameStateSnapshot, faction_id: int
    ) -> Optional[str]:
        return PendingDecisionDescription.NOMINATE_GOVERNORS

    def execute(
        self,
        game_id: int,
        faction_id: int,
        selection: Dict[str, Any],
        random_resolver: RandomResolver,
    ) -> ExecutionResult:
        game = Game.objects.get(id=game_id)
        faction = Faction.objects.get(game=game_id, id=faction_id)
        senators = list(Senator.objects.filter(game_id=game_id, alive=True))
        candidates = governor_candidates(senators)
        defeated_proposals = get_defeated_proposals(game)
        nominatable = nominatable_provinces(
            list(Province.objects.filter(game_id=game_id)),
            candidates,
            defeated_proposals,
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

        error = self._pairing_error(
            province, senator, nominatable, candidates, defeated_proposals
        )
        if error:
            return ExecutionResult(False, error)

        measure_params = {"province": province.id, "senator": senator.id}
        if has_defeated_proposal(game, Measure.Type.ELECT_GOVERNOR, measure_params):
            return ExecutionResult(False, "This proposal was previously rejected.")

        motion = Motion.objects.create(
            game=game,
            status=Motion.Status.VOTING,
            turn=game.turn,
            owner=faction,
            vote_modifiers={},
        )
        Measure.objects.create(
            motion=motion,
            type=Measure.Type.ELECT_GOVERNOR,
            position=0,
            parameters=measure_params,
        )

        motion.add_senator_role(senator.id, Motion.SenatorRole.NAMED_IN_PROPOSAL)
        senator.add_status_item(Senator.StatusItem.NAMED_IN_PROPOSAL)

        note = ""
        if requires_consent(senator, province, candidates, defeated_proposals):
            motion.add_senator_role(senator.id, Motion.SenatorRole.CONSENT_REQUIRED)
            senator.add_status_item(Senator.StatusItem.CONSENT_REQUIRED)
            note = f" {senator.display_name} must consent to govern again this turn."
        senator.save()
        motion.save(update_fields=["senator_roles"])

        log_proposal(game.id, faction, game, note=note)
        return ExecutionResult(True)
