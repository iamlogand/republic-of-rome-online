from typing import Any, Dict, Optional, List
from rorapp.actions.meta.action_base import ActionBase
from rorapp.actions.meta.execution_result import ExecutionResult
from rorapp.classes.faction_status_item import FactionStatusItem
from rorapp.classes.pending_decision_description import PendingDecisionDescription
from rorapp.classes.random_resolver import RandomResolver
from rorapp.game_state.game_state_live import GameStateLive
from rorapp.game_state.game_state_snapshot import GameStateSnapshot
from rorapp.helpers.proposal_available import consular_election_proposal_available
from rorapp.helpers.senate_proposal import senate_open_for_proposals
from rorapp.models import AvailableAction, Faction, Game, Senator, Log


class NominateConsulsAction(ActionBase):
    NAME = "Nominate consuls"
    POSITION = 0

    def is_allowed(
        self, game_state: GameStateLive | GameStateSnapshot, faction_id: int
    ) -> Optional[Faction]:

        faction = game_state.get_faction(faction_id)
        if (
            faction
            and senate_open_for_proposals(game_state, Game.SubPhase.CONSULAR_ELECTION)
            and consular_election_proposal_available(game_state)
            and not any(
                s
                for s in game_state.senators
                if s.has_status_item(Senator.StatusItem.UNANIMOUSLY_DEFEATED)
            )
            and (
                any(
                    s
                    for s in game_state.senators
                    if s.faction
                    and s.faction.id == faction.id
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

    def get_schema(
        self, snapshot: GameStateSnapshot, faction_id: int
    ) -> List[AvailableAction]:

        faction = self.is_allowed(snapshot, faction_id)
        if faction:
            candidate_senators = sorted(
                [
                    s
                    for s in snapshot.senators
                    if s.faction
                    and s.alive
                    and s.location == "Rome"
                    and not s.has_title(Senator.Title.ROME_CONSUL)
                    and not s.has_title(Senator.Title.FIELD_CONSUL)
                    and not s.has_title(Senator.Title.DICTATOR)
                    and not s.has_title(Senator.Title.PROCONSUL)
                ],
                key=lambda s: s.family_name,
            )

            defeated_pairs = []
            for proposal in snapshot.game.defeated_proposals:
                if proposal.startswith("Elect consuls "):
                    candidate_names = proposal[len("Elect consuls ") :].split(" and ")
                    candidates = sorted(
                        [
                            s
                            for s in candidate_senators
                            if s.display_name in candidate_names
                        ],
                        key=lambda s: s.family_name,
                    )
                    defeated_pairs.append(candidates)

            candidate_senators_set = set()
            for senator1 in candidate_senators:
                for senator2 in candidate_senators:
                    candidates = sorted(
                        [senator1, senator2],
                        key=lambda s: s.family_name,
                    )
                    if (
                        candidates not in defeated_pairs
                        and candidates[0] != candidates[1]
                    ):
                        candidate_senators_set.add(candidates[0])
                        candidate_senators_set.add(candidates[1])

            candidate_senators = sorted(
                candidate_senators_set,
                key=lambda s: s.family_name,
            )

            return [
                AvailableAction.objects.create(
                    game=snapshot.game,
                    faction=faction,
                    base_name=self.NAME,
                    position=self.POSITION,
                    field_descriptors=[
                        {
                            "type": "select",
                            "name": "Consul 1",
                            "group_by": "faction",
                            "options": [
                                {
                                    "value": s.id,
                                    "object_class": "senator",
                                    "id": s.id,
                                    "signals": {
                                        "consul_1": s.id,
                                    },
                                }
                                for s in candidate_senators
                            ],
                        },
                        {
                            "type": "select",
                            "name": "Consul 2",
                            "group_by": "faction",
                            "options": [
                                {
                                    "value": s.id,
                                    "object_class": "senator",
                                    "id": s.id,
                                    "conditions": [
                                        {
                                            "value1": "signal:consul_1",
                                            "operation": "!=",
                                            "value2": s.id,
                                        },
                                    ],
                                }
                                for s in candidate_senators
                            ],
                        },
                    ],
                )
            ]
        return []

    def get_pending_decision(
        self, snapshot: GameStateSnapshot, faction_id: int
    ) -> Optional[str]:
        return PendingDecisionDescription.NOMINATE_CONSULS

    def execute(
        self,
        game_id: int,
        faction_id: int,
        selection: Dict[str, Any],
        random_resolver: RandomResolver,
    ) -> ExecutionResult:

        game = Game.objects.get(id=game_id)
        faction = Faction.objects.get(game=game_id, id=faction_id)
        if not faction:
            return ExecutionResult(False)

        # Identify candidates
        senators = Senator.objects.filter(game=game_id)
        candidate_1_id = selection["Consul 1"]
        candidate_1 = senators.get(id=candidate_1_id)
        candidate_2_id = selection["Consul 2"]
        candidate_2 = senators.get(id=candidate_2_id)

        candidates = sorted([candidate_1, candidate_2], key=lambda s: s.family_name)

        for candidate in candidates:
            if (
                candidate.location != "Rome"
                or candidate.has_title(Senator.Title.ROME_CONSUL)
                or candidate.has_title(Senator.Title.FIELD_CONSUL)
                or candidate.has_title(Senator.Title.DICTATOR)
            ):
                return ExecutionResult(
                    False,
                    f"{candidate.display_name} is ineligible for consulship.",
                )

        # Check if these candidates were previously defeated
        current_proposal = f"Elect consuls {candidates[0].display_name} and {candidates[1].display_name}"
        if game.has_defeated_proposal(current_proposal):
            return ExecutionResult(False, "This proposal was previously rejected.")

        # Set current proposal
        game.current_proposal = current_proposal
        game.save()

        for candidate in candidates:
            candidate.add_status_item(Senator.StatusItem.NAMED_IN_PROPOSAL)
            candidate.save()

        # Handle tribune proposal
        is_tribune_proposal = faction.has_status_item(FactionStatusItem.PLAYED_TRIBUNE)
        if is_tribune_proposal:
            faction.remove_status_item(FactionStatusItem.PLAYED_TRIBUNE)
            faction.add_status_item(FactionStatusItem.PROPOSED_VIA_TRIBUNE)
            Log.create_object(
                game_id,
                f"{faction.display_name} used their tribune to propose the motion: {game.current_proposal}.",
            )
        else:
            presiding_magistrate = [
                s
                for s in faction.senators.all()
                if s.has_title(Senator.Title.PRESIDING_MAGISTRATE)
            ][0]
            Log.create_object(
                game_id,
                f"{presiding_magistrate.display_name} proposed the motion: {game.current_proposal}.",
            )
        faction.save()

        return ExecutionResult(True)
