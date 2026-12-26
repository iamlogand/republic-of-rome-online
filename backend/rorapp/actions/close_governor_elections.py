from typing import Any, Dict, Optional, List
from rorapp.actions.meta.base import ActionBase, ExecutionResult
from rorapp.classes.random_resolver import RandomResolver
from rorapp.classes.faction_status_item import FactionStatusItem
from rorapp.game_state.game_state_snapshot import GameStateSnapshot
from rorapp.helpers.hot.active_motion import has_active_proposal
from rorapp.helpers.hot.governor_election import governor_candidates, open_governorships
from rorapp.helpers.cold.senate_proposal import get_presiding_magistrate
from rorapp.models import AvailableAction, Faction, Game, Senator, Log


class CloseGovernorElectionsAction(ActionBase):
    NAME = "Close governor elections"
    POSITION = 2

    @classmethod
    def is_allowed(
        cls, game_state: GameStateSnapshot, faction_id: int
    ) -> Optional[Faction]:

        faction = game_state.get_faction(faction_id)
        if not faction:
            return None

        if not (
            game_state.game.phase == Game.Phase.SENATE
            and game_state.game.sub_phase == Game.SubPhase.GOVERNOR_ELECTIONS
            and not has_active_proposal(game_state.motions)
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
            game_state.defeated_measures,
        ):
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
        presiding_magistrate = get_presiding_magistrate(
            Senator.objects.filter(game=game)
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
