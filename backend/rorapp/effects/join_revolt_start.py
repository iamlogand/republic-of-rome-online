from rorapp.classes.faction_status_item import FactionStatusItem
from rorapp.classes.random_resolver import RandomResolver
from rorapp.effects.meta.base import EffectBase, EffectResult
from rorapp.game_state.game_state_snapshot import GameStateSnapshot
from rorapp.helpers.hot.campaign_properties import is_land_victory
from rorapp.helpers.hot.secondary_rebels import secondary_rebel_candidates
from rorapp.models import Game


class JoinRevoltStartEffect(EffectBase):
    PRIORITY = 10

    @classmethod
    def validate(cls, game_state: GameStateSnapshot) -> bool:
        return (
            game_state.game.phase == Game.Phase.REVOLUTION
            and game_state.game.sub_phase == Game.SubPhase.REVOLT_DECLARATION
            and not any(is_land_victory(c) for c in game_state.campaigns)
            and bool(secondary_rebel_candidates(game_state))
        )

    @classmethod
    def execute(
        cls, game_id: int, snapshot: GameStateSnapshot, random_resolver: RandomResolver
    ) -> EffectResult:
        candidates = secondary_rebel_candidates(snapshot)
        faction = candidates[0].faction
        assert faction is not None
        faction.add_status_item(FactionStatusItem.AWAITING_DECISION)
        faction.save()

        game = Game.objects.get(id=game_id)
        game.sub_phase = Game.SubPhase.JOINING_REVOLT
        game.save()
        return EffectResult()
