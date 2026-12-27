from rorapp.classes.faction_status_item import FactionStatusItem
from rorapp.classes.random_resolver import RandomResolver
from rorapp.effects.meta.base import EffectBase, EffectResult
from rorapp.game_state.game_state_snapshot import GameStateSnapshot
from rorapp.helpers.cold.senate_proposal import get_presiding_magistrate
from rorapp.helpers.hot.active_motion import has_active_motion
from rorapp.models import Game, Motion, Senator

_MOTION_SUB_PHASES = {
    Game.SubPhase.CONSULAR_ELECTION,
    Game.SubPhase.CENSOR_ELECTION,
    Game.SubPhase.DICTATOR_ELECTION,
    Game.SubPhase.GOVERNOR_ELECTIONS,
    Game.SubPhase.PROSECUTION,
    Game.SubPhase.OTHER_BUSINESS,
}


class CreateMotionEffect(EffectBase):
    PRIORITY = 10

    @classmethod
    def validate(cls, game_state: GameStateSnapshot) -> bool:
        if game_state.game.phase != Game.Phase.SENATE:
            return False
        if game_state.game.sub_phase not in _MOTION_SUB_PHASES:
            return False
        if has_active_motion(game_state.motions):
            return False

        # Don't create a motion while an election result is pending installation
        if any(
            s.has_status_item(Senator.StatusItem.INCOMING_CONSUL)
            or s.has_status_item(Senator.StatusItem.INCOMING_CENSOR)
            for s in game_state.senators
        ):
            return False

        # Tribunes cannot propose prosecutions
        tribune_faction = next(
            (
                f
                for f in game_state.factions
                if f.has_status_item(FactionStatusItem.PLAYED_TRIBUNE)
            ),
            None,
        )
        if tribune_faction and game_state.game.sub_phase == Game.SubPhase.PROSECUTION:
            return False

        # Must have a tribune faction or a presiding magistrate with a faction
        if not tribune_faction:
            presiding_magistrate = get_presiding_magistrate(game_state.senators)
            if not presiding_magistrate or not presiding_magistrate.faction_id:
                return False

        return True

    @classmethod
    def execute(
        cls, game_id: int, snapshot: GameStateSnapshot, random_resolver: RandomResolver
    ) -> EffectResult:
        from rorapp.models import Faction

        senators = list(Senator.objects.filter(game_id=game_id))
        factions = list(Faction.objects.filter(game_id=game_id))

        game = Game.objects.get(id=game_id)

        # Check if a faction played a tribune — they own the motion
        tribune_faction = next(
            (
                f
                for f in factions
                if f.has_status_item(FactionStatusItem.PLAYED_TRIBUNE)
            ),
            None,
        )

        # Tribunes cannot propose prosecutions
        if tribune_faction and game.sub_phase == Game.SubPhase.PROSECUTION:
            return EffectResult(executed=False)

        if tribune_faction:
            owner_id = tribune_faction.id
            proposed_via_tribune = True
        else:
            presiding_magistrate = get_presiding_magistrate(senators)
            if not presiding_magistrate or not presiding_magistrate.faction_id:
                return EffectResult(executed=False)
            owner_id = presiding_magistrate.faction_id
            proposed_via_tribune = False

        motion = Motion.objects.create(
            game_id=game_id,
            status=Motion.Status.BUILDING,
            owner_id=owner_id,
            proposed_via_tribune=proposed_via_tribune,
            turn=game.turn,
        )

        return EffectResult(new_building_motion_ids=[motion.id])
