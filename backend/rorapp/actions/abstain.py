from typing import Any, Dict, Optional, List
from rorapp.actions.meta.base import ActionBase, ExecutionResult
from rorapp.classes.random_resolver import RandomResolver
from rorapp.classes.faction_status_item import FactionStatusItem
from rorapp.game_state.game_state_snapshot import GameStateSnapshot
from rorapp.helpers.cold.active_motion import auto_submit_building_motion, get_voting_motion as get_voting_motion_cold
from rorapp.helpers.hot.active_motion import (
    get_voting_motion,
    has_active_proposal,
    has_pm_submittable_motion,
    motion_has_any_measure_type,
)
from rorapp.actions.helpers.cold.senate_voting import faction_senators_attending_senate
from rorapp.models import AvailableAction, Faction, Game, Measure, Senator, Log


class AbstainAction(ActionBase):
    NAME = "Abstain"
    POSITION = 3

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

        # §1.09.14: abstaining is not allowed during the passage or repeal
        # of a land bill
        if has_proposal:
            motion = get_voting_motion(game_state.motions)
            if motion and motion_has_any_measure_type(
                motion, [Measure.Type.PASS_LAND_BILL, Measure.Type.REPEAL_LAND_BILL]
            ):
                return None

        if has_proposal and faction.has_status_item(FactionStatusItem.CALLED_TO_VOTE):
            return faction

        if (
            has_proposal
            and is_pm
            and not faction.has_status_item(FactionStatusItem.DONE)
            and no_one_called
        ):
            return faction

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
        motion = get_voting_motion_cold(game)

        senators = faction_senators_attending_senate(game_id, faction)
        for senator in senators:
            senator.add_status_item(Senator.StatusItem.ABSTAINED)
        Senator.objects.bulk_update(senators, ["status_items"])

        if motion:
            motion.faction_abstain(faction.id, [s.id for s in senators])
            motion.save(update_fields=["senator_votes", "faction_voting_states"])

        Log.create_object(
            game_id,
            f"Senators in {faction.display_name} abstained.",
        )

        return ExecutionResult(True)
