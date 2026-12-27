from rorapp.classes.faction_status_item import FactionStatusItem
from rorapp.classes.random_resolver import RandomResolver
from rorapp.effects.meta.effect_base import EffectBase
from rorapp.game_state.game_state_snapshot import GameStateSnapshot
from rorapp.helpers.secondary_rebels import secondary_rebel_candidates
from rorapp.models import Game


class JoinRevoltStartEffect(EffectBase):

    def validate(self, game_state: GameStateSnapshot) -> bool:
        return (
            game_state.game.phase == Game.Phase.REVOLUTION
            and game_state.game.sub_phase == Game.SubPhase.REVOLT_DECLARATION
            and not any(c.land_victory for c in game_state.campaigns)
            and bool(secondary_rebel_candidates(game_state))
        )

    def execute(self, game_id: int, random_resolver: RandomResolver) -> bool:
        candidates = secondary_rebel_candidates(GameStateSnapshot(game_id))
        faction = candidates[0].faction
        assert faction is not None
        faction.add_status_item(FactionStatusItem.AWAITING_DECISION)
        faction.save()

        game = Game.objects.get(id=game_id)
        game.sub_phase = Game.SubPhase.JOINING_REVOLT
        game.save()
        return True
