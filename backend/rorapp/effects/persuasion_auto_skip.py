from rorapp.classes.faction_status_item import FactionStatusItem
from rorapp.classes.game_effect_item import GameEffect
from rorapp.classes.random_resolver import RandomResolver
from rorapp.effects.meta.base import EffectBase, EffectResult
from rorapp.game_state.game_state_snapshot import GameStateSnapshot
from rorapp.helpers.hot.effective_loyalty import get_effective_loyalty
from rorapp.helpers.hot.persuasion_modifier import persuasion_modifier
from rorapp.helpers.hot.persuasion_success_chance import persuasion_success_chance
from rorapp.models import Game, Senator


class PersuasionAutoSkipEffect(EffectBase):
    PRIORITY = 10

    @classmethod
    def validate(cls, game_state: GameStateSnapshot) -> bool:
        if not (
            game_state.game.phase == Game.Phase.FORUM
            and game_state.game.sub_phase == Game.SubPhase.PERSUASION_ATTEMPT
        ):
            return False

        current_faction = next(
            (
                f
                for f in game_state.factions
                if f.has_status_item(FactionStatusItem.CURRENT_INITIATIVE)
            ),
            None,
        )
        if not current_faction:
            return False

        persuaders = [
            s
            for s in game_state.senators
            if s.faction_id == current_faction.id and s.alive and s.location == "Rome"
        ]
        if not persuaders:
            return True

        targets = [
            s
            for s in game_state.senators
            if s.alive
            and s.location == "Rome"
            and s.faction_id != current_faction.id
            and not (
                s.faction_id is not None
                and Senator.Title.FACTION_LEADER.value in s.titles
            )
        ]
        if not targets:
            return True

        # A 0% attempt is still worth making with Blackmail (1.07.35), and hands
        # are secret while card counts are not
        if current_faction.card_count > 0:
            return False

        evil_omens = game_state.game.count_effect(GameEffect.EVIL_OMENS)
        loyalties = {
            t.id: get_effective_loyalty(t, game_state.senators) for t in targets
        }
        best_modifier = max(
            persuasion_modifier(p, t, loyalties[t.id], p.talents, evil_omens)
            for p in persuaders
            for t in targets
        )
        threshold = 9 if game_state.game.era_ends else 10
        return persuasion_success_chance(best_modifier, threshold) == 0

    @classmethod
    def execute(
        cls, game_id: int, snapshot: GameStateSnapshot, random_resolver: RandomResolver
    ) -> EffectResult:
        game = Game.objects.get(id=game_id)
        game.sub_phase = Game.SubPhase.ATTRACT_KNIGHT
        game.save()
        return EffectResult()
