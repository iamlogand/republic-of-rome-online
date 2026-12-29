from rorapp.classes.random_resolver import RandomResolver
from rorapp.classes.faction_status_item import FactionStatusItem
from rorapp.effects.meta.base import EffectBase, EffectResult
from rorapp.helpers.hot.faction_senators import get_faction_senators
from rorapp.game_state.game_state_snapshot import GameStateSnapshot
from rorapp.models import Game


class SponsorGamesAutoSkipEffect(EffectBase):
    PRIORITY = 10

    @classmethod
    def validate(cls, game_state: GameStateSnapshot) -> bool:
        if (
            game_state.game.phase == Game.Phase.FORUM
            and game_state.game.sub_phase == Game.SubPhase.SPONSOR_GAMES
        ):
            for faction in game_state.factions:
                if faction.has_status_item(FactionStatusItem.CURRENT_INITIATIVE):
                    return not any(
                        s.talents >= 7 and not s.captive
                        for s in get_faction_senators(game_state.senators, faction.id)
                    )
        return False

    @classmethod
    def execute(
        cls, game_id: int, snapshot: GameStateSnapshot, random_resolver: RandomResolver
    ) -> EffectResult:

        # Progress game
        game = Game.objects.get(id=game_id)
        game.sub_phase = Game.SubPhase.FACTION_LEADER
        game.save()
        return EffectResult()
