from rorapp.classes.game_effect_item import GameEffect
from rorapp.classes.random_resolver import RandomResolver
from rorapp.classes.faction_status_item import FactionStatusItem
from rorapp.effects.meta.base import EffectBase, EffectResult
from rorapp.game_state.game_state_snapshot import GameStateSnapshot
from rorapp.effects.helpers.cold.elect_governor import return_governor
from rorapp.helpers.cold.hrao import set_hrao
from rorapp.helpers.hot.text import format_list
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

        # Remove contributed and profiteered statuses, and last turn's returned governor status
        senators = Senator.objects.filter(game=game_id)
        for senator in senators:
            senator.remove_status_item(Senator.StatusItem.CONTRIBUTED)
            senator.clear_profiteered()
            senator.remove_status_item(Senator.StatusItem.RETURNED_GOVERNOR)
        Senator.objects.bulk_update(senators, ["status_items"])

        # Loyal governors roll to develop their provinces, with +1 for an honest governor (1.06.4)
        evil_omens_level = Game.objects.get(id=game_id).count_effect(
            GameEffect.EVIL_OMENS
        )
        developed = []
        rewarded = []
        development_details = []
        for province in (
            Province.objects.filter(
                game=game_id,
                governor__isnull=False,
                governor__rebel=False,
                developed=False,
            )
            .select_related("governor")
            .order_by("name")
        ):
            governor = province.governor
            assert governor is not None
            honest = not governor.has_status_item(Senator.StatusItem.CORRUPT)
            if random_resolver.roll_dice() + honest - evil_omens_level < 6:
                development_details.append(f"{province.name} was not developed.")
                continue
            province.developed = True
            developed.append(province)
            governor.influence += 3
            rewarded.append(governor)
            development_details.append(
                f"{governor.display_name} developed {province.name} and gained 3 influence."
            )
        Province.objects.bulk_update(developed, ["developed"])
        Senator.objects.bulk_update(rewarded, ["influence"])
        if developed:
            verb = "was" if len(developed) == 1 else "were"
            Log.create_object(
                game_id,
                f"{format_list([p.name for p in developed])} {verb} developed.",
                details=development_details,
            )

        # Reduce each governor's term, returning him to Rome once it runs out (1.06.6)
        returned = False
        serving = []
        for province in Province.objects.filter(
            game=game_id, governor__isnull=False, governor__rebel=False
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
