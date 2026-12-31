from typing import Any, Dict, List, Optional, Tuple
from rorapp.actions.meta.base import ActionBase, ExecutionResult
from rorapp.helpers.cold.game_properties import get_famine_severity
from rorapp.helpers.hot.game_properties import get_famine_severity as get_famine_severity_hot
from rorapp.classes.concession import GRAIN_CONCESSION_REVENUE, Concession
from rorapp.classes.random_resolver import RandomResolver
from rorapp.game_state.game_state_snapshot import GameStateSnapshot
from rorapp.models import AvailableAction, Faction, Game, Log, Senator


def _unclaimed_grain_concessions(
    game_state: GameStateSnapshot, faction_id: int
) -> List[Tuple[Senator, Concession]]:
    return [
        (s, c)
        for s in game_state.senators
        if s.faction and s.faction.id == faction_id and s.alive
        for c in s.get_concessions()
        if c in GRAIN_CONCESSION_REVENUE
        and not s.has_profiteered(c)
    ]


class ProfiteerFromFamineAction(ActionBase):
    NAME = "Profiteer from famine"
    POSITION = 3

    @classmethod
    def is_allowed(
        cls, game_state: GameStateSnapshot, faction_id: int
    ) -> Optional[Faction]:

        faction = game_state.get_faction(faction_id)
        if (
            faction
            and game_state.game.phase == Game.Phase.REVENUE
            and game_state.game.sub_phase == Game.SubPhase.REDISTRIBUTION
            and _unclaimed_grain_concessions(game_state, faction.id)
            and get_famine_severity_hot(game_state.wars, game_state.game) > 0
        ):
            return faction
        return None

    @classmethod
    def get_schema(
        cls, snapshot: GameStateSnapshot, faction: Faction
    ) -> List[AvailableAction]:
        severity = get_famine_severity_hot(snapshot.wars, snapshot.game)
        return [
            AvailableAction(
                game=snapshot.game,
                faction=faction,
                base_name=cls.NAME,
                position=cls.POSITION,
                field_descriptors=[
                    {
                        "type": "select",
                        "name": "Concession",
                        "options": [
                            {
                                "value": c.value,
                                "name": f"{c.display_name} (+{GRAIN_CONCESSION_REVENUE[c] * severity}T, -{severity + 1} Popularity)",
                            }
                            for _, c in _unclaimed_grain_concessions(
                                snapshot, faction.id
                            )
                        ],
                    },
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

        claim = next(
            (
                (s, c)
                for s, c in _unclaimed_grain_concessions(snapshot, faction_id)
                if c.value == selection["Concession"]
            ),
            None,
        )
        if claim is None:
            return ExecutionResult(False)
        senator, concession = claim

        # Revenue already paid the base income, so only the extra multiples are added (1.06.12)
        severity = get_famine_severity(snapshot.game)
        talents = GRAIN_CONCESSION_REVENUE[concession] * severity
        senator.talents += talents
        popularity_loss = -senator.change_popularity(-(severity + 1))
        senator.add_profiteered(concession)
        senator.save()

        message = f"{senator.display_name} profiteered from the famine on the {concession.display_name} Concession, earning an extra {talents}T."
        if popularity_loss > 0:
            message += f" He lost {popularity_loss} Popularity."
        Log.create_object(game_id=game_id, text=message)

        return ExecutionResult(True)
