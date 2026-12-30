from rorapp.classes.random_resolver import RandomResolver
from rorapp.classes.faction_status_item import FactionStatusItem
from rorapp.effects.meta.base import EffectBase, EffectResult
from rorapp.game_state.game_state_snapshot import GameStateSnapshot
from rorapp.effects.helpers.cold.elect_governor import return_governor
from rorapp.helpers.cold.hrao import set_hrao
from rorapp.models import Faction, Game, Log, Province, Senator


class RedistributionDoneEffect(EffectBase):
    PRIORITY = 10

    @classmethod
    def validate(cls, game_state: GameStateSnapshot) -> bool:
        return (
            game_state.game.phase == Game.Phase.REVENUE
            and game_state.game.sub_phase == Game.SubPhase.REDISTRIBUTION
            and all(f.has_status_item(FactionStatusItem.DONE) for f in game_state.factions)
        )

    @classmethod
    def execute(
        cls, game_id: int, snapshot: GameStateSnapshot, random_resolver: RandomResolver
    ) -> EffectResult:

        # Remove done status
        factions = Faction.objects.filter(game=game_id)
        for faction in factions:
            faction.remove_status_item(FactionStatusItem.DONE)
        Faction.objects.bulk_update(factions, ["status_items"])

        # Remove contributed, spoils and profiteered statuses, and last turn's returned governor status
        senators = Senator.objects.filter(game=game_id)
        for senator in senators:
            senator.remove_status_item(Senator.StatusItem.CONTRIBUTED)
            senator.remove_status_item(Senator.StatusItem.COLLECTED_SPOILS)
            senator.clear_profiteered()
            senator.remove_status_item(Senator.StatusItem.RETURNED_GOVERNOR)
        Senator.objects.bulk_update(senators, ["status_items"])

        # Reduce each governor's term, returning him to Rome once it runs out (1.06.6)
        returned = False
        serving = []
        for province in Province.objects.filter(
            game=game_id, governor__isnull=False
        ).select_related("governor").order_by("name"):
            governor = province.governor
            assert governor is not None and province.term is not None
            if province.term > 1:
                province.term -= 1
                serving.append(province)
                continue
            return_governor(province, governor)
            returned = True
            Log.create_object(
                game_id,
                f"{governor.display_name} completed his term as governor of {province.name} and returned to Rome.",
            )
        Province.objects.bulk_update(serving, ["term"])

        # A senator returning to Rome may outrank the HRAO (1.09.11)
        if returned:
            set_hrao(game_id)

        # Progress game
        game = Game.objects.get(id=game_id)
        game.phase = Game.Phase.FORUM
        game.sub_phase = Game.SubPhase.START
        game.save()
        return EffectResult()
