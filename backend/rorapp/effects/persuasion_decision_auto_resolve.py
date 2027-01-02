from rorapp.classes.faction_status_item import FactionStatusItem
from rorapp.classes.random_resolver import RandomResolver
from rorapp.effects.meta.base import EffectBase, EffectResult
from rorapp.game_state.game_state_snapshot import GameStateSnapshot
from rorapp.helpers.cold.resolve_persuasion import resolve_persuasion
from rorapp.models import Faction, Game, Senator


class PersuasionDecisionAutoResolveEffect(EffectBase):
    PRIORITY = 10

    """Auto-resolve persuasion when the persuader has no meaningful decision to make.

    This is the case when nobody spent any talents in the round, the persuader
    included, or when the persuader has no talents left to raise with (1.07.414).
    """

    @classmethod
    def validate(cls, game_state: GameStateSnapshot) -> bool:
        if not (
            game_state.game.phase == Game.Phase.FORUM
            and game_state.game.sub_phase == Game.SubPhase.PERSUASION_DECISION
        ):
            return False

        persuading_senator = next(
            (
                s
                for s in game_state.senators
                if s.has_status_item(Senator.StatusItem.PERSUADER)
            ),
            None,
        )
        if not persuading_senator:
            return False

        # Every round after the first opens with the persuader spending talents, so
        # any bribe on record means that he spent some in this one
        no_spending = not persuading_senator.get_bribe_amount() and not any(
            f.has_status_item(FactionStatusItem.COUNTER_BRIBED)
            for f in game_state.factions
        )
        no_talents = persuading_senator.talents == 0
        return no_spending or no_talents

    @classmethod
    def execute(
        cls, game_id: int, snapshot: GameStateSnapshot, random_resolver: RandomResolver
    ) -> EffectResult:
        persuading_senator = next(
            (
                s
                for s in Senator.objects.filter(game=game_id, alive=True)
                if s.has_status_item(Senator.StatusItem.PERSUADER)
            ),
            None,
        )
        target = next(
            (
                s
                for s in Senator.objects.filter(game=game_id, alive=True)
                if s.has_status_item(Senator.StatusItem.PERSUASION_TARGET)
            ),
            None,
        )
        if not persuading_senator or not target:
            return EffectResult(executed=False)

        resolve_persuasion(game_id, persuading_senator, target, False, random_resolver)
        return EffectResult()
