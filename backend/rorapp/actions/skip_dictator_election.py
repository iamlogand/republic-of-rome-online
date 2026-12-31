from typing import Any, Dict, List, Optional

from rorapp.actions.helpers.cold.senate_proposal import faction_can_propose
from rorapp.actions.meta.base import ActionBase, ExecutionResult
from rorapp.classes.faction_status_item import FactionStatusItem
from rorapp.classes.random_resolver import RandomResolver
from rorapp.game_state.game_state_snapshot import GameStateSnapshot
from rorapp.helpers.hot.active_motion import (
    has_active_proposal,
    unsubmitted_tribune_owner_ids,
)
from rorapp.models import AvailableAction, Faction, Game, Log, Motion


class SkipDictatorElectionAction(ActionBase):
    NAME = "Skip"
    POSITION = 101

    @classmethod
    def is_allowed(
        cls, game_state: GameStateSnapshot, faction_id: int
    ) -> Optional[Faction]:
        faction = game_state.get_faction(faction_id)
        owners = unsubmitted_tribune_owner_ids(game_state.motions)
        if (
            not (owners - {faction_id})
            and faction
            and game_state.game.phase == Game.Phase.SENATE
            and game_state.game.sub_phase == Game.SubPhase.DICTATOR_ELECTION
            and not has_active_proposal(game_state.motions)
            and faction_can_propose(game_state, faction)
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
        # Discard the election draft so the next sub-phase gets fresh options.
        Motion.objects.filter(
            game_id=game_id,
            turn=game.turn,
            owner_id=faction_id,
            status=Motion.Status.BUILDING,
        ).delete()
        factions = list(Faction.objects.filter(game=game_id))
        for f in factions:
            f.remove_status_item(FactionStatusItem.PROPOSED_VIA_TRIBUNE)
        Faction.objects.bulk_update(factions, ["status_items"])
        Log.create_object(
            game_id,
            "The Presiding Magistrate declined to call for a Dictator election.",
        )
        game.sub_phase = Game.SubPhase.CENSOR_ELECTION
        game.save()
        return ExecutionResult(True)
