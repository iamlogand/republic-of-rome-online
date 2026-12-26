from typing import Any, Dict, List, Optional

from rorapp.actions.meta.base import ActionBase, ExecutionResult
from rorapp.classes.random_resolver import RandomResolver
from rorapp.game_state.game_state_snapshot import GameStateSnapshot
from rorapp.helpers.hot.active_motion import get_voting_motion, motion_has_measure_type
from rorapp.helpers.hot.faction_senators import get_faction_senators
from rorapp.helpers.hot.text import format_list
from rorapp.models import AvailableAction, Faction, Game, Log, Measure, Senator


class AcceptLandBillSponsorshipAction(ActionBase):
    NAME = "Accept land bill sponsorship"
    POSITION = 0

    @classmethod
    def is_allowed(
        cls, game_state: GameStateSnapshot, faction_id: int
    ) -> Optional[Faction]:
        motion = get_voting_motion(game_state.motions)
        has_land_bill = motion is not None and motion_has_measure_type(motion, Measure.Type.PASS_LAND_BILL)
        if (
            game_state.game.sub_phase != Game.SubPhase.OTHER_BUSINESS
            or not has_land_bill
        ):
            return None
        faction = game_state.get_faction(faction_id)
        if faction and any(
            s for s in get_faction_senators(game_state.senators, faction.id)
            if s.has_status_item(Senator.StatusItem.CONSENT_REQUIRED)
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
        faction = Faction.objects.get(game=game_id, id=faction_id)
        accepted = []
        for senator in faction.senators.all():
            if senator.has_status_item(Senator.StatusItem.CONSENT_REQUIRED):
                senator.remove_status_item(Senator.StatusItem.CONSENT_REQUIRED)
                senator.save()
                accepted.append(senator)
        if accepted:
            names = format_list([s.display_name for s in accepted])
            Log.create_object(game_id, f"{names} agreed to sponsor the land bill.")
        return ExecutionResult(True)
