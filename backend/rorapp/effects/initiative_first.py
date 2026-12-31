from rorapp.classes.random_resolver import RandomResolver
from rorapp.classes.faction_status_item import FactionStatusItem
from rorapp.classes.game_effect_item import GameEffect
from rorapp.effects.meta.base import EffectBase, EffectResult
from rorapp.game_state.game_state_snapshot import GameStateSnapshot
from rorapp.models import Faction, Game, Log, Senator


class InitiativeFirstEffect(EffectBase):
    PRIORITY = 10

    """Find the faction with the HRAO and give them the first initiative."""

    @classmethod
    def validate(cls, game_state: GameStateSnapshot) -> bool:
        return (
            game_state.game.phase == Game.Phase.FORUM
            and game_state.game.sub_phase == Game.SubPhase.START
        )

    @classmethod
    def execute(
        cls, game_id: int, snapshot: GameStateSnapshot, random_resolver: RandomResolver
    ) -> EffectResult:
        # Passage of time: remove temporary event effects from the forum (§1.07.1)
        game = Game.objects.get(id=game_id)
        permanent_effects = {
            GameEffect.LAND_BILL_2.value,
            GameEffect.LAND_BILL_3.value,
            # The Rhodian alliance stays until rejected or its war is defeated (1.07.21)
            GameEffect.RHODIAN_ALLIANCE.value,
        }
        original_effects = list(game.effects)
        expiring_effects = [
            effect_value
            for effect_value in original_effects
            if effect_value.split(":")[0] not in permanent_effects
        ]
        for effect_value in expiring_effects:
            base_name = effect_value.split(":")[0]
            game.remove_effect(GameEffect(base_name))
            Log.create_object(game_id, f"The {base_name.title()} has ended.")
        game.save()

        factions = [
            f
            for f in Faction.objects.filter(game=game_id)
            if not f.has_status_item(FactionStatusItem.DONE)
        ]
        for faction in factions:
            if any(
                s.has_title(Senator.Title.HRAO)
                for s in Senator.objects.filter(
                    game=game_id, faction=faction.id, alive=True
                )
            ):
                faction.add_status_item(FactionStatusItem.CURRENT_INITIATIVE)
                faction.add_initiative(1)
                faction.save()

                game = Game.objects.get(id=game_id)
                game.sub_phase = Game.SubPhase.INITIATIVE_ROLL
                game.save()
                return EffectResult()
        return EffectResult(executed=False)
