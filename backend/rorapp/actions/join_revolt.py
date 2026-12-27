from typing import Any, Dict, List, Optional

from rorapp.actions.meta.action_base import ActionBase
from rorapp.actions.meta.execution_result import ExecutionResult
from rorapp.classes.faction_status_item import FactionStatusItem
from rorapp.classes.pending_decision_description import PendingDecisionDescription
from rorapp.classes.random_resolver import RandomResolver
from rorapp.game_state.game_state_live import GameStateLive
from rorapp.game_state.game_state_snapshot import GameStateSnapshot
from rorapp.helpers.declare_revolt import REVOLT_LOCATION
from rorapp.helpers.hrao import set_hrao
from rorapp.helpers.kill_senator import leave_campaigns
from rorapp.helpers.revolt_strength import update_revolt_strength
from rorapp.helpers.secondary_rebels import secondary_rebel_candidates
from rorapp.helpers.text import format_list
from rorapp.models import (
    AvailableAction,
    Faction,
    Game,
    Log,
    Province,
    Senator,
    War,
)


class JoinRevoltAction(ActionBase):
    NAME = "Join revolt"
    POSITION = 0

    def is_allowed(
        self, game_state: GameStateLive | GameStateSnapshot, faction_id: int
    ) -> Optional[Faction]:
        faction = game_state.get_faction(faction_id)
        if (
            faction
            and game_state.game.phase == Game.Phase.REVOLUTION
            and game_state.game.sub_phase == Game.SubPhase.JOINING_REVOLT
            and faction.has_status_item(FactionStatusItem.AWAITING_DECISION)
        ):
            return faction
        return None

    def get_schema(
        self, snapshot: GameStateSnapshot, faction_id: int
    ) -> List[AvailableAction]:
        faction = self.is_allowed(snapshot, faction_id)
        if not faction:
            return []
        return [
            AvailableAction.objects.create(
                game=snapshot.game,
                faction=faction,
                base_name=self.NAME,
                position=self.POSITION,
                field_descriptors=[
                    {
                        "type": "multiselect",
                        "name": "Senators",
                        "options": [
                            {"value": s.id, "object_class": "senator", "id": s.id}
                            for s in sorted(
                                secondary_rebel_candidates(snapshot),
                                key=lambda s: s.family_name,
                            )
                        ],
                    },
                ],
            )
        ]

    def get_pending_decision(
        self, snapshot: GameStateSnapshot, faction_id: int
    ) -> Optional[str]:
        return PendingDecisionDescription.DECIDE_WHO_JOINS_REVOLT

    def execute(
        self,
        game_id: int,
        faction_id: int,
        selection: Dict[str, Any],
        random_resolver: RandomResolver,
    ) -> ExecutionResult:
        selected = selection.get("Senators")
        if not isinstance(selected, list) or not all(
            str(i).isdecimal() for i in selected
        ):
            return ExecutionResult(False, "Invalid senator selected.")
        selected_ids = {int(i) for i in selected}
        candidates = secondary_rebel_candidates(GameStateSnapshot(game_id))
        joining = [s for s in candidates if s.id in selected_ids]
        if len(joining) != len(selected_ids):
            return ExecutionResult(False, "Invalid senator selected.")

        governor_ids = set(
            Province.objects.filter(game=game_id).values_list("governor_id", flat=True)
        )
        for senator in joining:
            if not senator.has_title(Senator.Title.MASTER_OF_HORSE):
                leave_campaigns(senator)
            senator.rebel = True
            if senator.id not in governor_ids:
                senator.location = REVOLT_LOCATION
            senator.save()

        faction = Faction.objects.get(game=game_id, id=faction_id)
        if joining:
            names = format_list([s.display_name for s in joining])
            Log.create_object(game_id, f"{names} joined the revolt.")
            set_hrao(game_id)
            update_revolt_strength(
                War.objects.get(
                    game=game_id,
                    primary_rebel__isnull=False,
                    status=War.Status.ACTIVE,
                )
            )
        else:
            Log.create_object(
                game_id,
                f"The other senators of {faction.display_name} stayed loyal to the "
                "State.",
            )

        faction.remove_status_item(FactionStatusItem.AWAITING_DECISION)
        faction.save()
        return ExecutionResult(True)
