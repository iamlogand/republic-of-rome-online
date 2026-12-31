from rorapp.classes.game_effect_item import GameEffect
from rorapp.classes.random_resolver import RandomResolver
from rorapp.effects.meta.base import EffectBase, EffectResult
from rorapp.game_state.game_state_snapshot import GameStateSnapshot
from rorapp.helpers.cold.enemy_leaders import get_matching_enemy_leaders
from rorapp.helpers.hot.game_data import get_senator_codes
from rorapp.helpers.cold.kill_senator import kill_senators
from rorapp.helpers.hot.text import format_list
from rorapp.models import Game, Senator, Log, War


class MortalityEffect(EffectBase):
    PRIORITY = 10

    @classmethod
    def validate(cls, game_state: GameStateSnapshot) -> bool:
        return (
            game_state.game.phase == Game.Phase.MORTALITY
            and game_state.game.sub_phase == Game.SubPhase.START
        )

    @classmethod
    def execute(
        cls, game_id: int, snapshot: GameStateSnapshot, random_resolver: RandomResolver
    ) -> EffectResult:
        game = Game.objects.get(id=game_id)

        # Activate any imminent wars
        wars = War.objects.filter(game=game_id, status=War.Status.IMMINENT).order_by(
            "index"
        )
        activated_series_names = []
        for war in wars:
            if war.series_name not in activated_series_names:
                war.status = War.Status.ACTIVE
                war.save()
                activated_series_names.append(war.series_name)
                message = f"The {war.name} has become active."

                inactive_leaders = list(
                    get_matching_enemy_leaders(game_id, war, active=False)
                )
                if bool(inactive_leaders):
                    for leader in inactive_leaders:
                        leader.active = True
                        leader.save()
                    leaders_text = format_list([l.name for l in inactive_leaders])
                    message += f" The war is joined by {leaders_text}."
                Log.create_object(game_id, message)

        # Kill senators
        senators = Senator.objects.filter(game=game_id, alive=True)
        codes = {str(code) for code in random_resolver.draw_mortality_chits()}
        victims = [s for s in senators if get_senator_codes(s.code)[0] in codes]
        kill_senators(victims)

        if not victims:
            Log.create_object(
                game_id,
                "All senators have survived the Mortality Phase.",
            )

        # Progress game
        game = Game.objects.get(id=game_id)
        game.phase = Game.Phase.REVENUE
        game.sub_phase = Game.SubPhase.START
        game.save()
        return EffectResult()
