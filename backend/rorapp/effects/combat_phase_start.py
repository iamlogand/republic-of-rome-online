from collections import defaultdict
from typing import Dict, List

from rorapp.classes.random_resolver import RandomResolver
from rorapp.effects.meta.base import EffectBase, EffectResult
from rorapp.game_state.game_state_snapshot import GameStateSnapshot
from rorapp.helpers.hot.matching_wars import earlier_wars_without_commander
from rorapp.helpers.hot.text import format_list
from rorapp.models import Campaign, Game, Log, War


class CombatPhaseStartEffect(EffectBase):
    PRIORITY = 10

    @classmethod
    def validate(cls, game_state: GameStateSnapshot) -> bool:
        return (
            game_state.game.phase == Game.Phase.COMBAT
            and game_state.game.sub_phase == Game.SubPhase.START
        )

    @classmethod
    def execute(
        cls, game_id: int, snapshot: GameStateSnapshot, random_resolver: RandomResolver
    ) -> EffectResult:
        game = Game.objects.get(id=game_id)
        campaigns = (
            Campaign.objects.filter(game=game.id, dissolved=False)
            .exclude(war__status=War.Status.DEFEATED)
            .exclude(commander__rebel=True)
            .select_related("war", "commander")
            .order_by("id")
        )
        blocking_wars = {
            war.id: earlier_wars_without_commander(
                war, snapshot.wars, snapshot.campaigns
            )
            for war in snapshot.wars
        }

        # Set campaigns to pending, except those that may not attack yet (1.07.332)
        held_back: Dict[War, List[str]] = defaultdict(list)
        for campaign in campaigns:
            if not blocking_wars[campaign.war_id]:
                campaign.pending = True
            elif campaign.commander:
                held_back[campaign.war].append(campaign.commander.display_name)
        Campaign.objects.bulk_update(campaigns, ["pending"])

        for war, commander_names in held_back.items():
            earlier_wars = format_list(
                [f"the {w.name}" for w in blocking_wars[war.id]]
            )
            Log.create_object(
                game_id,
                f"{format_list(commander_names)} could not attack the {war.name} because Rome did not prosecute {earlier_wars}.",
            )

        # Progress game
        game.sub_phase = Game.SubPhase.RESOLUTION
        game.save()
        return EffectResult()
