from typing import Any, Dict, List, Optional, Tuple
from rorapp.actions.meta.action_base import ActionBase
from rorapp.actions.meta.execution_result import ExecutionResult
from rorapp.classes.game_effect_item import GameEffect
from rorapp.classes.random_resolver import RandomResolver
from rorapp.game_state.game_state_live import GameStateLive
from rorapp.game_state.game_state_snapshot import GameStateSnapshot
from rorapp.helpers.game_data import load_provinces
from rorapp.models import AvailableAction, Faction, Game, Log, Province, Senator


def _governors_yet_to_collect(
    game_state: GameStateLive | GameStateSnapshot, faction_id: int
) -> List[Tuple[Senator, Province]]:
    provinces = {p.governor_id: p for p in game_state.provinces if p.governor_id}
    return sorted(
        [
            (s, provinces[s.id])
            for s in game_state.senators
            if s.id in provinces
            and s.faction_id == faction_id
            and not s.has_status_item(Senator.StatusItem.COLLECTED_SPOILS)
        ],
        key=lambda pair: pair[0].family_name,
    )


class CollectProvincialSpoilsAction(ActionBase):
    NAME = "Collect provincial spoils"
    POSITION = 4

    def is_allowed(
        self, game_state: GameStateLive | GameStateSnapshot, faction_id: int
    ) -> Optional[Faction]:

        faction = game_state.get_faction(faction_id)
        if (
            faction
            and game_state.game.phase == Game.Phase.REVENUE
            and game_state.game.sub_phase == Game.SubPhase.REDISTRIBUTION
            and _governors_yet_to_collect(game_state, faction.id)
        ):
            return faction
        return None

    def get_schema(
        self, snapshot: GameStateSnapshot, faction_id: int
    ) -> List[AvailableAction]:

        faction = self.is_allowed(snapshot, faction_id)
        if not faction:
            return []

        return [
            AvailableAction.objects.create(
                game=snapshot.game,
                faction=faction,
                base_name=self.NAME,
                position=self.POSITION,
                field_descriptors=[
                    {
                        "type": "select",
                        "name": "Governor",
                        "options": [
                            {"value": s.id, "object_class": "senator", "id": s.id}
                            for s, _ in _governors_yet_to_collect(snapshot, faction.id)
                        ],
                    },
                ],
            )
        ]

    def execute(
        self,
        game_id: int,
        faction_id: int,
        selection: Dict[str, Any],
        random_resolver: RandomResolver,
    ) -> ExecutionResult:

        game_state = GameStateLive(game_id)
        claim = next(
            (
                (s, p)
                for s, p in _governors_yet_to_collect(game_state, faction_id)
                if s.id == int(selection["Governor"])
            ),
            None,
        )
        if claim is None:
            return ExecutionResult(False)
        governor, province = claim

        game = game_state.game
        side = "developed" if province.developed else "undeveloped"
        spoils = random_resolver.roll_dice_expression(
            load_provinces()[province.name][side]["spoils"]
        ) - game.count_effect(GameEffect.EVIL_OMENS)

        # The governor need not pay a negative result, so the State does (1.06.13)
        if spoils > 0:
            governor.talents += spoils
        elif spoils < 0:
            game.state_treasury += spoils
            game.save()
        was_corrupt = governor.has_status_item(Senator.StatusItem.CORRUPT)
        governor.add_status_item(Senator.StatusItem.CORRUPT)
        governor.add_status_item(Senator.StatusItem.COLLECTED_SPOILS)
        governor.save()

        if spoils > 0:
            message = f"{governor.display_name} exploited {province.name} for {spoils}T"
        else:
            message = f"{governor.display_name} exploited {province.name} but gained nothing"
        consequences = []
        if spoils < 0:
            consequences.append(f"costing the State {-spoils}T")
        if not was_corrupt:
            consequences.append("becoming corrupt")
        if consequences:
            message += ", " + " and ".join(consequences)
        Log.create_object(game_id=game_id, text=f"{message}.")

        return ExecutionResult(True)
