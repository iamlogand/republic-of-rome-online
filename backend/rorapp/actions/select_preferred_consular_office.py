from typing import Any, Dict, Optional, List
from rorapp.actions.meta.base import ActionBase
from rorapp.actions.meta.execution_result import ExecutionResult
from rorapp.classes.random_resolver import RandomResolver
from rorapp.game_state.game_state_live import GameStateLive
from rorapp.game_state.game_state_snapshot import GameStateSnapshot
from rorapp.helpers.active_motion import has_active_proposal
from rorapp.models import AvailableAction, Faction, Game, Senator, Log


class SelectPreferredConsularOfficeAction(ActionBase):
    NAME = "Select preferred consular office"
    POSITION = 0

    @classmethod
    def is_allowed(
        cls, game_state: GameStateLive | GameStateSnapshot, faction_id: int
    ) -> Optional[Faction]:
        faction = game_state.get_faction(faction_id)
        if (
            faction
            and game_state.game.phase == Game.Phase.SENATE
            and game_state.game.sub_phase == Game.SubPhase.CONSULAR_ELECTION
            and not has_active_proposal(game_state.game)
            and len(
                [
                    s
                    for s in game_state.senators
                    if s.faction
                    and s.faction.id == faction.id
                    and s.has_status_item(Senator.StatusItem.INCOMING_CONSUL)
                ]
            )
            == 1
            and any(
                s
                for s in game_state.senators
                if s.faction
                and s.faction.id == faction.id
                and s.has_status_item(Senator.StatusItem.INCOMING_CONSUL)
                and not s.has_status_item(Senator.StatusItem.PREFERS_ROME_CONSUL)
                and not s.has_status_item(Senator.StatusItem.PREFERS_FIELD_CONSUL)
            )
        ):
            return faction
        return None

    @classmethod
    def get_schema(
        cls, snapshot: GameStateSnapshot, faction_id: int
    ) -> List[AvailableAction]:

        faction = cls.is_allowed(snapshot, faction_id)
        if not faction:
            return []
        consul = next(
            s
            for s in snapshot.senators
            if s.faction
            and s.faction.id == faction.id
            and s.has_status_item(Senator.StatusItem.INCOMING_CONSUL)
            and not s.has_status_item(Senator.StatusItem.PREFERS_ROME_CONSUL)
            and not s.has_status_item(Senator.StatusItem.PREFERS_FIELD_CONSUL)
        )
        return [AvailableAction.objects.create(
            game=snapshot.game,
            faction=faction,
            base_name=cls.NAME,
            position=cls.POSITION,
            field_descriptors=[
                {
                    "type": "select",
                    "name": consul.display_name,
                    "options": [
                        {
                            "value": "Rome Consul",
                            "name": "Rome Consul",
                        },
                        {
                            "value": "Field Consul",
                            "name": "Field Consul",
                        },
                    ],
                }
            ],
        )]


    @classmethod
    def execute(
        cls,
        game_id: int,
        faction_id: int,
        selection: Dict[str, Any],
        random_resolver: RandomResolver,
    ) -> ExecutionResult:

        senator = [
            s
            for s in Senator.objects.filter(game=game_id, faction=faction_id)
            if s.has_status_item(Senator.StatusItem.INCOMING_CONSUL)
        ][0]
        preferred_office = selection[senator.display_name]
        if preferred_office == "Rome Consul":
            senator.remove_status_item(Senator.StatusItem.PREFERS_FIELD_CONSUL)
            senator.add_status_item(Senator.StatusItem.PREFERS_ROME_CONSUL)
        else:
            senator.remove_status_item(Senator.StatusItem.PREFERS_ROME_CONSUL)
            senator.add_status_item(Senator.StatusItem.PREFERS_FIELD_CONSUL)

        senator.save()
        return ExecutionResult(True)
