from rorapp.classes.random_resolver import RandomResolver
from rorapp.classes.faction_status_item import FactionStatusItem
from rorapp.effects.meta.base import EffectBase, EffectResult
from rorapp.game_state.game_state_snapshot import GameStateSnapshot
from rorapp.helpers.hot.get_next_faction_in_order import get_next_faction_in_order
from rorapp.models import Faction, Game


class InitiativeNextEffect(EffectBase):
    PRIORITY = 10

    """Pass the next initiative to the next faction."""

    @classmethod
    def validate(cls, game_state: GameStateSnapshot) -> bool:
        return (
            game_state.game.phase == Game.Phase.FORUM
            and game_state.game.sub_phase == Game.SubPhase.END
        )

    @classmethod
    def execute(
        cls, game_id: int, snapshot: GameStateSnapshot, random_resolver: RandomResolver
    ) -> EffectResult:
        factions = Faction.objects.filter(game=game_id)

        for initiative_index in reversed(Faction.INITIATIVE_INDICES):
            for faction in factions:
                if faction.has_initiative(initiative_index):
                    game = Game.objects.get(id=game_id)
                    if initiative_index == Faction.INITIATIVE_INDICES[-1]:
                        # Last initiative has been taken
                        for faction in factions:
                            faction.clear_initiatives()
                        Faction.objects.bulk_update(factions, ["status_items"])
                        game.phase = Game.Phase.FORUM
                        game.sub_phase = Game.SubPhase.PUTTING_ROME_IN_ORDER
                        game.save()
                        return EffectResult()

                    # Figure out which faction is next
                    next_faction = get_next_faction_in_order(factions, faction.position)

                    if not next_faction.get_initiatives():
                        # Next faction hasn't yet took an initiative
                        next_faction.add_initiative(initiative_index + 1)
                        next_faction.add_status_item(
                            FactionStatusItem.CURRENT_INITIATIVE
                        )
                        next_faction.save()
                        game.sub_phase = Game.SubPhase.INITIATIVE_ROLL
                    else:
                        # All factions have taken at least one initiative
                        game.sub_phase = Game.SubPhase.INITIATIVE_AUCTION
                    game.save()
                    return EffectResult()
        return EffectResult(executed=False)
