from typing import Any, Dict, Optional, List
from rorapp.actions.meta.action_base import ActionBase
from rorapp.actions.meta.execution_result import ExecutionResult
from rorapp.classes.pending_decision_description import PendingDecisionDescription
from rorapp.classes.random_resolver import RandomResolver
from rorapp.classes.faction_status_item import FactionStatusItem
from rorapp.game_state.game_state_live import GameStateLive
from rorapp.game_state.game_state_snapshot import GameStateSnapshot
from rorapp.helpers.active_motion import get_defeated_proposals, has_active_proposal
from rorapp.helpers.governor_election import governor_candidates, open_governorships
from rorapp.models import AvailableAction, Faction, Game, Senator, Log


class CloseGovernorElectionsAction(ActionBase):
    NAME = "Close governor elections"
    POSITION = 2

    def is_allowed(
        self, game_state: GameStateLive | GameStateSnapshot, faction_id: int
    ) -> Optional[Faction]:

        faction = game_state.get_faction(faction_id)
        if not faction:
            return None

        if not (
            game_state.game.phase == Game.Phase.SENATE
            and game_state.game.sub_phase == Game.SubPhase.GOVERNOR_ELECTIONS
            and not has_active_proposal(game_state.game)
            and not any(
                f.has_status_item(FactionStatusItem.CALLED_TO_VOTE)
                for f in game_state.factions
            )
        ):
            return None

        # Only the PM's faction can close governor elections
        if not any(
            s
            for s in game_state.senators
            if s.faction
            and s.faction.id == faction.id
            and s.has_title(Senator.Title.PRESIDING_MAGISTRATE)
        ):
            return None

        # May only close once all vacant provinces are filled or exhausted (1.09.5)
        if open_governorships(
            game_state.provinces,
            governor_candidates(game_state.senators),
            get_defeated_proposals(game_state.game),
        ):
            return None

        return faction

    def get_schema(
        self, snapshot: GameStateSnapshot, faction_id: int
    ) -> List[AvailableAction]:

        faction = self.is_allowed(snapshot, faction_id)
        if faction:
            return [
                AvailableAction.objects.create(
                    game=snapshot.game,
                    faction=faction,
                    base_name=self.NAME,
                    position=self.POSITION,
                    field_descriptors=[],
                )
            ]
        return []

    def get_pending_decision(
        self, snapshot: GameStateSnapshot, faction_id: int
    ) -> Optional[str]:
        return PendingDecisionDescription.CLOSE_GOVERNOR_ELECTIONS

    def execute(
        self,
        game_id: int,
        faction_id: int,
        selection: Dict[str, Any],
        random_resolver: RandomResolver,
    ) -> ExecutionResult:
        game = Game.objects.get(id=game_id)
        presiding_magistrate = next(
            (
                s
                for s in Senator.objects.filter(game=game)
                if s.has_title(Senator.Title.PRESIDING_MAGISTRATE)
            ),
            None,
        )
        if presiding_magistrate is None:
            return ExecutionResult(False)

        Log.create_object(
            game_id,
            f"{presiding_magistrate.display_name} closed governor elections.",
        )

        game.sub_phase = Game.SubPhase.OTHER_BUSINESS
        game.save()

        return ExecutionResult(True)
