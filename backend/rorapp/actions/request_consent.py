from typing import Any, Dict, List, Optional

from rorapp.actions.meta.base import ActionBase, ExecutionResult
from rorapp.actions.helpers.hot.consent_log_text import consent_request_text
from rorapp.actions.helpers.hot.senator_options import senator_option
from rorapp.classes.random_resolver import RandomResolver
from rorapp.game_state.game_state_snapshot import GameStateSnapshot
from rorapp.helpers.hot.consent import requestable
from rorapp.models import AvailableAction, Faction, Game, Log


class RequestConsentAction(ActionBase):
    NAME = "Request consent"
    POSITION = 0

    @classmethod
    def is_allowed(
        cls, game_state: GameStateSnapshot, faction_id: int
    ) -> Optional[Faction]:
        if game_state.game.phase != Game.Phase.SENATE:
            return None

        if requestable(game_state, faction_id):
            return game_state.get_faction(faction_id)
        return None

    @classmethod
    def get_schema(
        cls, snapshot: GameStateSnapshot, faction: Faction
    ) -> List[AvailableAction]:
        senator_ids = requestable(snapshot, faction.id)
        if not senator_ids:
            return []

        senators = [
            s for s in snapshot.senators if s.id in senator_ids
        ]
        senators.sort(key=lambda s: s.family_name)

        return [
            AvailableAction(
                game=snapshot.game,
                faction=faction,
                base_name=cls.NAME,
                position=cls.POSITION,
                field_descriptors=[
                    {
                        "type": "select",
                        "name": "Senator",
                        "options": [senator_option(s) for s in senators],
                    }
                ],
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
        senator_id = selection.get("Senator")
        if not senator_id:
            return ExecutionResult(False, "No senator selected.")

        # Native select values arrive as strings, but snapshot IDs are integers.
        if isinstance(senator_id, str):
            try:
                senator_id = int(senator_id)
            except ValueError:
                return ExecutionResult(False, "Invalid senator ID.")
        if not isinstance(senator_id, int) or isinstance(senator_id, bool):
            return ExecutionResult(False, "Invalid senator ID.")

        senator = snapshot.get_senator(senator_id)
        measure = requestable(snapshot, faction_id).get(senator_id)
        if not senator or not measure:
            return ExecutionResult(False, "No measure requires consent from this senator.")

        measure.request_consent(senator.id)
        measure.save(update_fields=["consents"])

        Log.create_object(
            game_id,
            consent_request_text(senator.display_name, measure.type),
        )

        return ExecutionResult(True)
