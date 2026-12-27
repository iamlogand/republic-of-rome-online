from typing import Any, Dict, Optional, List
from rorapp.actions.meta.base import ActionBase, ExecutionResult
from rorapp.classes.random_resolver import RandomResolver
from rorapp.classes.faction_status_item import FactionStatusItem
from rorapp.game_state.game_state_snapshot import GameStateSnapshot
from rorapp.helpers.cold.active_motion import auto_submit_building_motion, get_voting_motion
from rorapp.helpers.hot.active_motion import has_active_proposal, has_pm_submittable_motion
from rorapp.actions.helpers.cold.senate_voting import (
    faction_senators_attending_senate,
    record_faction_vote,
)
from rorapp.models import AvailableAction, Faction, Game, Senator


class VoteYeaAction(ActionBase):
    NAME = "Vote yea"
    POSITION = 1

    @classmethod
    def is_allowed(
        cls, game_state: GameStateSnapshot, faction_id: int
    ) -> Optional[Faction]:

        faction = game_state.get_faction(faction_id)
        if not faction:
            return None
        if game_state.game.phase != Game.Phase.SENATE:
            return None
        if game_state.game.sub_phase == Game.SubPhase.ASSASSINATION_RESOLUTION:
            return None
        if any(
            s
            for s in game_state.senators
            if s.has_status_item(Senator.StatusItem.CONSENT_REQUIRED)
        ):
            return None

        has_proposal = has_active_proposal(game_state.motions)
        is_pm = any(
            s
            for s in game_state.senators
            if s.faction
            and s.faction.id == faction.id
            and s.has_title(Senator.Title.PRESIDING_MAGISTRATE)
        )
        no_one_called = not any(
            f
            for f in game_state.factions
            if f.has_status_item(FactionStatusItem.CALLED_TO_VOTE)
        )

        # Called faction can vote on an active proposal
        if has_proposal and faction.has_status_item(FactionStatusItem.CALLED_TO_VOTE):
            return faction

        # PM can vote first on an active proposal
        if (
            has_proposal
            and is_pm
            and not faction.has_status_item(FactionStatusItem.DONE)
            and no_one_called
        ):
            return faction

        # PM can vote to auto-submit a ready motion
        if (
            not has_proposal
            and is_pm
            and not faction.has_status_item(FactionStatusItem.DONE)
            and no_one_called
            and has_pm_submittable_motion(game_state.motions, faction_id)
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
        success, error = auto_submit_building_motion(
            game_id, faction_id, proposed_via_tribune=False
        )
        if not success:
            return ExecutionResult(False, error)

        faction = Faction.objects.get(game=game_id, id=faction_id)
        faction.remove_status_item(FactionStatusItem.CALLED_TO_VOTE)
        faction.add_status_item(FactionStatusItem.DONE)
        faction.save()

        game = Game.objects.get(id=game_id)
        motion = get_voting_motion(game)
        senators = faction_senators_attending_senate(game_id, faction)
        record_faction_vote(game_id, faction, "yea", motion, senators)

        return ExecutionResult(True)
