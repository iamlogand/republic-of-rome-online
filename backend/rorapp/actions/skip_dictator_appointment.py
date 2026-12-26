from typing import Any, Dict, Optional, List
from rorapp.actions.meta.base import ActionBase, ExecutionResult
from rorapp.classes.random_resolver import RandomResolver
from rorapp.classes.faction_status_item import FactionStatusItem
from rorapp.game_state.game_state_snapshot import GameStateSnapshot
from rorapp.helpers.hot.faction_senators import get_faction_senators
from rorapp.models import AvailableAction, Faction, Game, Log, Senator


class SkipDictatorAppointmentAction(ActionBase):
    NAME = "Skip"
    POSITION = 101

    @classmethod
    def is_allowed(
        cls, game_state: GameStateSnapshot, faction_id: int
    ) -> Optional[Faction]:
        faction = game_state.get_faction(faction_id)
        if (
            faction
            and game_state.game.phase == Game.Phase.SENATE
            and game_state.game.sub_phase == Game.SubPhase.DICTATOR_APPOINTMENT
            and not faction.has_status_item(FactionStatusItem.SKIPPED)
            and not faction.has_status_item(FactionStatusItem.DONE)
            and any(
                s for s in get_faction_senators(game_state.senators, faction.id)
                if s.has_title(Senator.Title.ROME_CONSUL)
                or s.has_title(Senator.Title.FIELD_CONSUL)
            )
        ):
            return faction
        return None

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
        game = Game.objects.get(id=game_id)
        faction = Faction.objects.get(game=game_id, id=faction_id)
        faction.add_status_item(FactionStatusItem.SKIPPED)
        faction.save()
        Log.create_object(
            game_id,
            f"{faction.display_name} declined to nominate a Dictator.",
        )
        game.save()
        return ExecutionResult(True)
