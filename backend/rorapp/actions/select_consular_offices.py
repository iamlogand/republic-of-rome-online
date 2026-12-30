from typing import Any, Dict, Optional, List
from rorapp.actions.meta.base import ActionBase, ExecutionResult
from rorapp.classes.random_resolver import RandomResolver
from rorapp.game_state.game_state_snapshot import GameStateSnapshot
from rorapp.helpers.hot.active_motion import has_active_proposal
from rorapp.helpers.hot.faction_senators import get_faction_senators
from rorapp.helpers.cold.transfer_power_consuls import transfer_power_consuls
from rorapp.models import AvailableAction, Faction, Game, Senator, Log


class SelectConsularOfficesAction(ActionBase):
    NAME = "Select consular offices"
    POSITION = 0

    @classmethod
    def is_allowed(
        cls, game_state: GameStateSnapshot, faction_id: int
    ) -> Optional[Faction]:
        faction = game_state.get_faction(faction_id)
        if (
            faction
            and game_state.game.phase == Game.Phase.SENATE
            and game_state.game.sub_phase == Game.SubPhase.CONSULAR_ELECTION
            and not has_active_proposal(game_state.motions)
            and len(
                [
                    s for s in get_faction_senators(game_state.senators, faction.id)
                    if s.has_status_item(Senator.StatusItem.INCOMING_CONSUL)
                ]
            )
            == 2
        ):
            return faction
        return None

    @classmethod
    def get_schema(
        cls, snapshot: GameStateSnapshot, faction: Faction
    ) -> List[AvailableAction]:
        consuls = sorted(
            [
                s for s in get_faction_senators(snapshot.senators, faction.id)
                if s.has_status_item(Senator.StatusItem.INCOMING_CONSUL)
            ],
            key=lambda s: s.family_name,
        )
        return [AvailableAction(
            game=snapshot.game,
            faction=faction,
            base_name=cls.NAME,
            position=cls.POSITION,
            field_descriptors=[
                {
                    "type": "select",
                    "name": consuls[0].display_name,
                    "options": [
                        {
                            "value": "Rome Consul",
                            "name": "Rome Consul",
                            "signals": {
                                "first_title": "Rome Consul",
                            },
                        },
                        {
                            "value": "Field Consul",
                            "name": "Field Consul",
                            "signals": {
                                "first_title": "Field Consul",
                            },
                        },
                    ],
                },
                {
                    "type": "select",
                    "name": consuls[1].display_name,
                    "options": [
                        {
                            "value": "Rome Consul",
                            "name": "Rome Consul",
                            "conditions": [
                                {
                                    "value1": "signal:first_title",
                                    "operation": "!=",
                                    "value2": "Rome Consul",
                                },
                            ],
                        },
                        {
                            "value": "Field Consul",
                            "name": "Field Consul",
                            "conditions": [
                                {
                                    "value1": "signal:first_title",
                                    "operation": "!=",
                                    "value2": "Field Consul",
                                },
                            ],
                        },
                    ],
                },
            ],
        )]


    @classmethod
    def execute(
        cls,
        game_id: int,
        faction_id: int,
        snapshot: GameStateSnapshot,
        selection: Dict[str, Any],
        random_resolver: RandomResolver,
    ) -> ExecutionResult:

        senators = Senator.objects.filter(game=game_id, alive=True)

        consuls = [
            s for s in senators if s.has_status_item(Senator.StatusItem.INCOMING_CONSUL)
        ]
        rome_consul: Optional[Senator] = None
        field_consul: Optional[Senator] = None
        for consul in consuls:
            selected_office = selection[consul.display_name]
            if selected_office == "Rome Consul":
                rome_consul = consul
            else:
                field_consul = consul

        if (
            not rome_consul
            or not field_consul
            or selection[rome_consul.display_name] != "Rome Consul"
            or selection[field_consul.display_name] != "Field Consul"
        ):
            return ExecutionResult(False)

        Log.create_object(
            game_id,
            f"{rome_consul.display_name} agreed to be Rome Consul and {field_consul.display_name} agreed to be Field Consul.",
        )

        result = transfer_power_consuls(game_id, rome_consul.id, field_consul.id)

        return ExecutionResult(result)
