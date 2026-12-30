from typing import Any, Dict, List, Optional

from rorapp.actions.meta.base import ActionBase, ExecutionResult
from rorapp.actions.helpers.hot.consent_log_text import consent_refuse_text
from rorapp.classes.random_resolver import RandomResolver
from rorapp.game_state.game_state_snapshot import GameStateSnapshot
from rorapp.helpers.hot.consent import pending_request
from rorapp.models import AvailableAction, Faction, Game, Log


class RefuseConsentAction(ActionBase):
    NAME = "Refuse consent"
    POSITION = 1

    @classmethod
    def is_allowed(
        cls, game_state: GameStateSnapshot, faction_id: int
    ) -> Optional[Faction]:
        if game_state.game.phase != Game.Phase.SENATE:
            return None

        faction = game_state.get_faction(faction_id)
        if not faction:
            return None

        pending = pending_request(game_state)
        return faction if pending and pending[1].faction_id == faction_id else None

    @classmethod
    def get_schema(
        cls, snapshot: GameStateSnapshot, faction: Faction
    ) -> List[AvailableAction]:
        return [
            AvailableAction(
                game=snapshot.game,
                faction=faction,
                base_name=cls.NAME,
                position=cls.POSITION,
                field_descriptors=[],
            )
        ]

    @classmethod
    def execute(
        cls,
        game_id: int,
        faction_id: int,
        snapshot: GameStateSnapshot,
        selection: Dict[str, Any],
        random_resolver: RandomResolver,
    ) -> ExecutionResult:
        pending = pending_request(snapshot)
        if not pending or pending[1].faction_id != faction_id:
            return ExecutionResult(False, "No pending consent request found.")

        measure, senator = pending
        measure.refuse_consent(senator.id)
        measure.save(update_fields=["consents"])

        Log.create_object(
            game_id,
            consent_refuse_text(senator.display_name, measure.type),
        )

        return ExecutionResult(True)
