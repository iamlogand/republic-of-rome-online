from typing import Any, Dict, Optional, List
from rorapp.actions.meta.base import ActionBase, ExecutionResult
from rorapp.classes.random_resolver import RandomResolver
from rorapp.game_state.game_state_snapshot import GameStateSnapshot
from rorapp.actions.helpers.hot.dictator_candidates import get_eligible_master_of_horse_candidates
from rorapp.actions.helpers.hot.senator_options import senator_option
from rorapp.helpers.hot.faction_senators import get_faction_senators
from rorapp.models import AvailableAction, Faction, Game, Log, Senator


class SelectMasterOfHorseAction(ActionBase):
    NAME = "Select Master of Horse"
    POSITION = 0

    @classmethod
    def is_allowed(
        cls, game_state: GameStateSnapshot, faction_id: int
    ) -> Optional[Faction]:
        faction = game_state.get_faction(faction_id)
        if not faction:
            return None
        if not (
            game_state.game.phase == Game.Phase.SENATE
            and game_state.game.sub_phase == Game.SubPhase.MASTER_OF_HORSE_APPOINTMENT
        ):
            return None
        # Faction must control the Dictator senator
        has_dictator = any(
            s for s in get_faction_senators(game_state.senators, faction.id)
            if s.has_title(Senator.Title.DICTATOR)
        )
        if not has_dictator:
            return None
        return faction

    @classmethod
    def get_schema(
        cls, snapshot: GameStateSnapshot, faction: Faction
    ) -> List[AvailableAction]:
        dictator = next(
            s for s in snapshot.senators if s.has_title(Senator.Title.DICTATOR)
        )
        candidates = sorted(
            get_eligible_master_of_horse_candidates(snapshot.senators, dictator.id),
            key=lambda s: s.family_name,
        )

        return [
            AvailableAction(
                game=snapshot.game,
                faction=faction,
                base_name=cls.NAME,
                position=cls.POSITION,
                field_descriptors=[
                    {
                        "type": "select",
                        "name": "Master of Horse",
                        "group_by": "faction",
                        "options": [
                            senator_option(s)
                            for s in candidates
                        ],
                    }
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
        game = Game.objects.get(id=game_id)
        senator_id = selection["Master of Horse"]
        master_of_horse = Senator.objects.get(id=senator_id)

        master_of_horse.add_title(Senator.Title.MASTER_OF_HORSE)
        master_of_horse.influence += 3
        master_of_horse.save()

        if master_of_horse.faction:
            Log.create_object(
                game_id,
                f"{master_of_horse.display_name} of {master_of_horse.faction.display_name} was appointed Master of Horse. He gained 3 Influence.",
            )

        game.sub_phase = Game.SubPhase.CENSOR_ELECTION
        game.save()

        return ExecutionResult(True)
