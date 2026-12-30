from django.utils.timezone import now
from rorapp.classes.random_resolver import RandomResolver
from rorapp.effects.meta.base import EffectBase, EffectResult
from rorapp.game_state.game_state_snapshot import GameStateSnapshot
from rorapp.helpers.hot.consul_for_life import get_consul_for_life
from rorapp.helpers.hot.text import format_list
from rorapp.models import Faction, Game, Log, Senator


class GameOverEraEndsEffect(EffectBase):
    PRIORITY = 0

    @classmethod
    def validate(cls, game_state: GameStateSnapshot) -> bool:
        return (
            game_state.game.phase == Game.Phase.FORUM
            and game_state.game.sub_phase == Game.SubPhase.ERA_ENDS
        )

    @classmethod
    def execute(
        cls, game_id: int, snapshot: GameStateSnapshot, random_resolver: RandomResolver
    ) -> EffectResult:
        game = Game.objects.get(id=game_id)
        factions = list(Faction.objects.filter(game=game_id).order_by("position"))

        # A Consul for Life alive at the end of the Forum Phase wins (1.12.2)
        consul_for_life = get_consul_for_life(
            Senator.objects.filter(game=game_id, alive=True)
        )
        if consul_for_life and consul_for_life.faction:
            game.finished_on = now()
            game.save()
            Log.create_object(
                game_id,
                f"The era has ended! {consul_for_life.display_name} ruled as Consul "
                f"for Life, so {consul_for_life.faction.display_name} wins.",
            )
            return EffectResult()

        # Only non-rebel, non-Captive senators count towards the win (1.12.2)
        def counted_senators(faction):
            return Senator.objects.filter(
                game=game_id,
                faction=faction,
                alive=True,
                rebel=False,
                captor__isnull=True,
            )

        # Compute faction influence totals
        def faction_influence(faction):
            return sum(s.influence for s in counted_senators(faction))

        influence_map = {f.id: faction_influence(f) for f in factions}
        max_inf = max(influence_map.values(), default=0)
        winners = [f for f in factions if influence_map[f.id] == max_inf]

        # Tie-breaker 1: highest individual senator influence
        if len(winners) > 1:

            def max_senator_inf(faction):
                return max(
                    (s.influence for s in counted_senators(faction)),
                    default=0,
                )

            best = max(max_senator_inf(f) for f in winners)
            winners = [f for f in winners if max_senator_inf(f) == best]

        # Tie-breaker 2: total votes
        if len(winners) > 1:

            def faction_votes(faction):
                return sum(
                    s.votes for s in counted_senators(faction) if s.location == "Rome"
                )

            best = max(faction_votes(f) for f in winners)
            winners = [f for f in winners if faction_votes(f) == best]

        game.finished_on = now()
        game.save()
        influence = influence_map[winners[0].id]
        if len(winners) == 1:
            message = f"The era has ended! {winners[0].display_name} wins with {influence} influence."
        else:
            names = format_list([f.display_name for f in winners])
            message = f"The era has ended! {names} share the win with {influence} influence each."
        Log.create_object(game_id, message)
        return EffectResult()
