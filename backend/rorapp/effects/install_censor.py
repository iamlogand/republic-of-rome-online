from rorapp.classes.random_resolver import RandomResolver
from rorapp.effects.meta.base import EffectBase, EffectResult
from rorapp.game_state.game_state_snapshot import GameStateSnapshot
from rorapp.models import Game, Log, Senator


class InstallCensorEffect(EffectBase):
    PRIORITY = 10

    @classmethod
    def validate(cls, game_state: GameStateSnapshot) -> bool:
        return (
            game_state.game.phase == Game.Phase.SENATE
            and game_state.game.sub_phase == Game.SubPhase.CENSOR_ELECTION
            and any(
                s.has_status_item(Senator.StatusItem.INCOMING_CENSOR)
                for s in game_state.senators
            )
        )

    @classmethod
    def execute(
        cls, game_id: int, snapshot: GameStateSnapshot, random_resolver: RandomResolver
    ) -> EffectResult:
        game = Game.objects.get(id=game_id)
        senators = Senator.objects.filter(game=game_id, alive=True)

        censor = next(
            (
                s
                for s in senators
                if s.has_status_item(Senator.StatusItem.INCOMING_CENSOR)
            ),
            None,
        )
        if not censor:
            return EffectResult(executed=False)

        # Remove presiding magistrate from current holder
        for senator in senators:
            if senator.has_title(Senator.Title.PRESIDING_MAGISTRATE):
                senator.remove_title(Senator.Title.PRESIDING_MAGISTRATE)
                senator.save()

        # Install the censor
        censor.remove_status_item(Senator.StatusItem.INCOMING_CENSOR)
        censor.add_title(Senator.Title.CENSOR)
        censor.add_title(Senator.Title.PRESIDING_MAGISTRATE)
        censor.influence += 5
        censor.save()

        Log.create_object(
            game_id,
            f"{censor.display_name} was elected Censor. He gained 5 Influence.",
        )
        Log.create_object(
            game_id,
            f"{censor.display_name} took over as Presiding Magistrate to conduct prosecutions.",
        )

        # Transition to prosecution sub-phase
        game.sub_phase = Game.SubPhase.PROSECUTION
        game.prosecutions_remaining = 2
        game.save()

        return EffectResult()
