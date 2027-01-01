from rorapp.classes.faction_status_item import FactionStatusItem
from rorapp.classes.random_resolver import RandomResolver
from rorapp.effects.meta.base import EffectBase, EffectResult
from rorapp.game_state.game_state_snapshot import GameStateSnapshot
from rorapp.helpers.hot.active_motion import (
    has_active_proposal,
    unsubmitted_tribune_owner_ids,
)
from rorapp.helpers.hot.presiding_magistrate import find_presiding_magistrate_faction
from rorapp.models import Faction, Game, Motion


class AdjournmentStartEffect(EffectBase):
    # Anything the last motion set off, such as an open governorship, comes first
    PRIORITY = 20

    @classmethod
    def validate(cls, game_state: GameStateSnapshot) -> bool:
        return (
            game_state.game.phase == Game.Phase.SENATE
            and game_state.game.sub_phase == Game.SubPhase.OTHER_BUSINESS
            and game_state.game.senate_adjourned
            and not has_active_proposal(game_state.motions)
            and not unsubmitted_tribune_owner_ids(game_state.motions)
        )

    @classmethod
    def execute(
        cls, game_id: int, snapshot: GameStateSnapshot, random_resolver: RandomResolver
    ) -> EffectResult:
        # The presiding magistrate gave up the floor by closing the meeting
        Motion.objects.filter(game=game_id, status=Motion.Status.BUILDING).delete()

        # Everyone is asked, tribune or not, because hands are secret (1.04.9)
        presiding_faction = find_presiding_magistrate_faction(snapshot)
        factions = [f for f in snapshot.factions if f != presiding_faction]
        for faction in factions:
            faction.add_status_item(FactionStatusItem.AWAITING_DECISION)
        Faction.objects.bulk_update(factions, ["status_items"])

        game = Game.objects.get(id=game_id)
        game.sub_phase = Game.SubPhase.ADJOURNMENT
        game.save()
        return EffectResult()
