from typing import Any, Dict, Optional, List
from rorapp.actions.meta.base import ActionBase, ExecutionResult
from rorapp.classes.faction_status_item import FactionStatusItem
from rorapp.classes.random_resolver import RandomResolver
from rorapp.helpers.hot.active_motion import has_active_proposal
from rorapp.actions.helpers.cold.senate_proposal import faction_can_propose
from rorapp.game_state.game_state_snapshot import GameStateSnapshot
from rorapp.models import AvailableAction, Faction, Game, Log, Senator


class CloseSenateAction(ActionBase):
    NAME = "Close Senate"
    POSITION = 100

    @classmethod
    def is_allowed(
        cls, game_state: GameStateSnapshot, faction_id: int
    ) -> Optional[Faction]:

        faction = game_state.get_faction(faction_id)
        if (
            faction
            and game_state.game.phase == Game.Phase.SENATE
            and game_state.game.sub_phase == Game.SubPhase.OTHER_BUSINESS
            and not has_active_proposal(game_state.motions)
            and faction_can_propose(game_state, faction, allow_tribune=False)
            and not any(
                f
                for f in game_state.factions
                if f.has_status_item(FactionStatusItem.PLAYED_TRIBUNE)
            )
        ):
            return faction
        return None

    @classmethod
    def get_schema(
        cls, snapshot: GameStateSnapshot, faction: Faction
    ) -> List[AvailableAction]:

        return [AvailableAction(
            game=snapshot.game,
            faction=faction,
            base_name=cls.NAME,
            position=cls.POSITION,
            field_descriptors=[],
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

        game = Game.objects.get(id=game_id)

        presiding_magistrate = None
        for senator in Senator.objects.filter(game=game):
            if senator.has_title(Senator.Title.PRESIDING_MAGISTRATE):
                senator.remove_title(Senator.Title.PRESIDING_MAGISTRATE)
                senator.save()
                presiding_magistrate = senator
        if presiding_magistrate is None:
            return ExecutionResult(False)

        Log.create_object(
            game_id,
            f"{presiding_magistrate.display_name}, the presiding magistrate, closed the Senate meeting.",
        )

        game.sub_phase = Game.SubPhase.END
        game.save()

        return ExecutionResult(True)
