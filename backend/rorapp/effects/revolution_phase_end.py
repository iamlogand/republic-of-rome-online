from rorapp.classes.faction_status_item import FactionStatusItem
from rorapp.classes.random_resolver import RandomResolver
from rorapp.effects.meta.base import EffectBase, EffectResult
from rorapp.game_state.game_state_snapshot import GameStateSnapshot
from rorapp.helpers.hot.campaign_properties import is_land_victory
from rorapp.effects.helpers.cold.declare_revolt import march_on_rome
from rorapp.helpers.hot.hrao import MAJOR_OFFICES
from rorapp.helpers.hot.text import format_list, pluralize
from rorapp.helpers.cold.veteran_desertion import desert_to_primary_rebel
from rorapp.helpers.hot.secondary_rebels import secondary_rebel_candidates
from rorapp.models import Campaign, Faction, Game, Log, Senator


class RevolutionPhaseEndEffect(EffectBase):
    PRIORITY = 10

    @classmethod
    def validate(cls, game_state: GameStateSnapshot) -> bool:
        if game_state.game.phase != Game.Phase.REVOLUTION:
            return False
        if game_state.game.sub_phase == Game.SubPhase.JOINING_REVOLT:
            return not any(
                f.has_status_item(FactionStatusItem.AWAITING_DECISION)
                for f in game_state.factions
            )
        return (
            game_state.game.sub_phase == Game.SubPhase.REVOLT_DECLARATION
            and not any(is_land_victory(c) for c in game_state.campaigns)
            and not secondary_rebel_candidates(game_state)
        )

    @classmethod
    def execute(
        cls, game_id: int, snapshot: GameStateSnapshot, random_resolver: RandomResolver
    ) -> EffectResult:
        factions = Faction.objects.filter(game=game_id)
        for faction in factions:
            faction.remove_status_item(FactionStatusItem.AWAITING_DECISION)
            faction.remove_status_item(FactionStatusItem.DONE)
        Faction.objects.bulk_update(factions, ["status_items"])

        game = Game.objects.get(id=game_id)
        senators = list(Senator.objects.filter(game=game_id, rebel=True))
        if any(
            senator.has_status_item(Senator.StatusItem.DECLARED_REVOLT)
            for senator in senators
        ):
            for senator in senators:
                if senator.has_status_item(Senator.StatusItem.DECLARED_REVOLT):
                    march_on_rome(
                        Campaign.objects.get(game=game_id, commander=senator)
                    )
                senator.remove_status_item(Senator.StatusItem.DECLARED_REVOLT)
                # Once the rebels are determined, each returns his concessions and
                # loses his knights and offices (1.11.33)
                forfeited = []
                released_concessions = senator.get_concessions()
                if released_concessions:
                    names = [c.value for c in released_concessions]
                    noun = "concession" if len(names) == 1 else "concessions"
                    forfeited.append(f"the {format_list(names)} {noun}")
                if senator.knights:
                    forfeited.append(f"his {pluralize(senator.knights, 'knight')}")
                if forfeited:
                    Log.create_object(
                        game_id,
                        f"{senator.display_name} forfeited {format_list(forfeited)}.",
                    )
                for concession in released_concessions:
                    game.add_concession(concession)
                senator.clear_concessions()
                senator.knights = 0
                for office in MAJOR_OFFICES:
                    senator.remove_title(office)
            Senator.objects.bulk_update(
                senators, ["status_items", "titles", "concessions", "knights"]
            )
            desert_to_primary_rebel(game_id)

        sounded_out = list(
            Senator.objects.filter(
                game=game_id,
                status_items__contains=[Senator.StatusItem.SWAYED_LEGIONS.value],
            )
        )
        for senator in sounded_out:
            senator.remove_status_item(Senator.StatusItem.SWAYED_LEGIONS)
        Senator.objects.bulk_update(sounded_out, ["status_items"])

        # Progress game
        game.phase = Game.Phase.MORTALITY
        game.sub_phase = Game.SubPhase.START
        game.turn += 1
        game.save()

        return EffectResult()
