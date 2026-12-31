from typing import Any, Dict, List, Optional

from rorapp.actions.meta.base import ActionBase, ExecutionResult
from rorapp.classes.random_resolver import RandomResolver
from rorapp.game_state.game_state_snapshot import GameStateSnapshot
from rorapp.helpers.cold.hrao import set_hrao
from rorapp.actions.helpers.hot.senator_options import senator_option
from rorapp.models import AvailableAction, Faction, Log, Senator


def ransomable_captives(
    game_state: GameStateSnapshot, faction: Faction
) -> List[Senator]:
    """Captives whose own and faction treasuries can pay the ransom (1.10.71)."""

    return sorted(
        (
            s
            for s in game_state.senators
            if s.faction_id == faction.id
            and s.alive
            and s.captive
            and s.talents + faction.treasury >= s.ransom
        ),
        key=lambda s: s.family_name,
    )


class PayRansomAction(ActionBase):
    NAME = "Pay ransom"
    POSITION = 3

    @classmethod
    def is_allowed(
        cls, game_state: GameStateSnapshot, faction_id: int
    ) -> Optional[Faction]:
        faction = game_state.get_faction(faction_id)
        if not faction or not ransomable_captives(game_state, faction):
            return None
        return faction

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
                field_descriptors=[
                    {
                        "type": "select",
                        "name": "Captive",
                        "options": [
                            senator_option(s, signals={
                                "ransom": s.ransom,
                                "min_from_treasury": max(0, s.ransom - s.talents),
                                "max_from_treasury": min(
                                    faction.treasury, s.ransom
                                ),
                            })
                            for s in ransomable_captives(snapshot, faction)
                        ],
                    },
                    {
                        "type": "calculation",
                        "name": "Ransom",
                        "value": "signal:ransom",
                        "conditions": [
                            {"value1": "signal:ransom", "operation": ">", "value2": 0}
                        ],
                    },
                    {
                        "type": "number",
                        "name": "Talents from the Faction Treasury",
                        "min": ["signal:min_from_treasury"],
                        "max": ["signal:max_from_treasury"],
                    },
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
        faction = Faction.objects.get(game=game_id, id=faction_id)
        captive = Senator.objects.filter(
            game=game_id,
            faction=faction_id,
            alive=True,
            captor__isnull=False,
            id=selection["Captive"],
        ).first()
        if not captive:
            return ExecutionResult(False, "Invalid Captive selected.")

        # Ransom money comes from the captive's own and faction treasuries (1.10.71)
        ransom = captive.ransom
        from_treasury = int(selection.get("Talents from the Faction Treasury", 0))
        if from_treasury < 0 or from_treasury > min(faction.treasury, ransom):
            return ExecutionResult(False, "The Faction Treasury cannot pay that much.")
        if ransom - from_treasury > captive.talents:
            return ExecutionResult(
                False, f"{captive.display_name} cannot cover the rest of the ransom."
            )

        faction.treasury -= from_treasury
        faction.save()
        captive.talents -= ransom - from_treasury
        captive.captor = None
        # Captives return to Rome when ransomed (1.10.71)
        captive.location = "Rome"
        captive.save()

        Log.create_object(
            game_id, f"{captive.display_name} was ransomed for {ransom}T and returned to Rome."
        )
        set_hrao(game_id)
        return ExecutionResult(True)
