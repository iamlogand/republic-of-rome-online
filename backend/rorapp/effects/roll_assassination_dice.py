from rorapp.classes.faction_status_item import FactionStatusItem
from rorapp.classes.game_effect_item import GameEffect
from rorapp.classes.random_resolver import RandomResolver
from rorapp.effects.meta.base import EffectBase, EffectResult
from rorapp.game_state.game_state_snapshot import GameStateSnapshot
from rorapp.helpers.cold.assassination_participants import get_assassination_participants
from rorapp.models import Game, Senator


class RollAssassinationDiceEffect(EffectBase):
    PRIORITY = 10

    @classmethod
    def validate(cls, game_state: GameStateSnapshot) -> bool:
        return (
            game_state.game.phase == Game.Phase.SENATE
            and game_state.game.sub_phase == Game.SubPhase.ASSASSINATION_RESOLUTION
            and game_state.game.assassination_roll_result is None
        )

    @classmethod
    def execute(
        cls, game_id: int, snapshot: GameStateSnapshot, random_resolver: RandomResolver
    ) -> EffectResult:
        game = Game.objects.get(id=game_id)
        senators = list(Senator.objects.filter(game=game_id, alive=True))
        assassin, target = get_assassination_participants(senators)
        if assassin is None or target is None:
            return EffectResult(executed=False)

        roll = random_resolver.roll_dice(1)
        modified = roll + game.assassination_roll_modifier - game.count_effect(GameEffect.EVIL_OMENS)

        # Store the modifier-adjusted result; bodyguard cards may subtract from it later
        game.assassination_roll_result = modified

        if modified <= 2:
            assassin.add_status_item(Senator.StatusItem.CAUGHT)
            assassin.save()

        # Give the target faction a chance to play secret bodyguards if the assassin
        # is not already caught AND the target faction has any cards (hidden information:
        # we don't reveal whether they hold a bodyguard card specifically).
        if modified > 2 and target.faction:
            target_faction = target.faction
            if target_faction.cards:
                target_faction.add_status_item(FactionStatusItem.AWAITING_DECISION)
                target_faction.save()

        game.save()
        return EffectResult()
