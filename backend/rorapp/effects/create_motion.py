from rorapp.classes.faction_status_item import FactionStatusItem
from rorapp.classes.random_resolver import RandomResolver
from rorapp.effects.meta.effect_base import EffectBase
from rorapp.game_state.game_state_snapshot import GameStateSnapshot
from rorapp.measures.meta.pipeline import run_pipeline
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

    def validate(self, game_state: GameStateSnapshot) -> bool:
        if game_state.game.phase != Game.Phase.SENATE:
            return False
        if game_state.game.sub_phase not in _MOTION_SUB_PHASES:
            return False
        if game_state.game.current_proposal:
            return False
        has_active_motion = any(
            m
            for m in Motion.objects.filter(game=game_state.game)
            if m.status in (Motion.Status.BUILDING, Motion.Status.VOTING)
        )
        if has_active_motion:
            return False

        # Don't create a motion while an election result is pending installation
        if any(
            s.has_status_item(Senator.StatusItem.INCOMING_CONSUL)
            or s.has_status_item(Senator.StatusItem.INCOMING_CENSOR)
            for s in game_state.senators
        ):
            return False

        return True

    def execute(self, game_id: int, random_resolver: RandomResolver) -> bool:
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
            return False

        if tribune_faction:
            owner_id = tribune_faction.id
            proposed_via_tribune = True
        else:
            presiding_magistrate = next(
                (
                    s
                    for s in senators
                    if s.has_title(Senator.Title.PRESIDING_MAGISTRATE)
                ),
                None,
            )
            if not presiding_magistrate or not presiding_magistrate.faction_id:
                return False
            owner_id = presiding_magistrate.faction_id
            proposed_via_tribune = False

        motion = Motion.objects.create(
            game_id=game_id,
            status=Motion.Status.BUILDING,
            owner_id=owner_id,
            proposed_via_tribune=proposed_via_tribune,
        )

        run_pipeline(motion)
        return True
