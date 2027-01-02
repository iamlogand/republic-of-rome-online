from rorapp.classes.faction_status_item import FactionStatusItem
from rorapp.classes.random_resolver import RandomResolver
from rorapp.effects.meta.base import EffectBase, EffectResult
from rorapp.game_state.game_state_snapshot import GameStateSnapshot
from rorapp.helpers.hot.active_motion import get_pending_motion
from rorapp.models import Faction, Game, Senator


class AdjournmentEndEffect(EffectBase):
    PRIORITY = 10

    @classmethod
    def validate(cls, game_state: GameStateSnapshot) -> bool:
        return (
            game_state.game.phase == Game.Phase.SENATE
            and game_state.game.sub_phase == Game.SubPhase.ADJOURNMENT
            and (
                get_pending_motion(game_state.motions) is not None
                or not any(
                    f.has_status_item(FactionStatusItem.AWAITING_DECISION)
                    for f in game_state.factions
                )
            )
        )

    @classmethod
    def execute(
        cls, game_id: int, snapshot: GameStateSnapshot, random_resolver: RandomResolver
    ) -> EffectResult:
        game = Game.objects.get(id=game_id)

        # A tribune keeps the senate open for a single proposal (1.09.6)
        if get_pending_motion(snapshot.motions):
            factions = list(Faction.objects.filter(game=game_id))
            for faction in factions:
                faction.remove_status_item(FactionStatusItem.AWAITING_DECISION)
            Faction.objects.bulk_update(factions, ["status_items"])
            game.sub_phase = Game.SubPhase.OTHER_BUSINESS
            game.save()
            return EffectResult()

        for senator in Senator.objects.filter(game=game_id):
            if senator.has_title(Senator.Title.PRESIDING_MAGISTRATE):
                senator.remove_title(Senator.Title.PRESIDING_MAGISTRATE)
                senator.save()
        game.sub_phase = Game.SubPhase.END
        game.save()
        return EffectResult()
