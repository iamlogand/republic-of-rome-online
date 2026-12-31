from rorapp.classes.random_resolver import RandomResolver
from rorapp.effects.meta.base import EffectBase, EffectResult
from rorapp.game_state.game_state_snapshot import GameStateSnapshot
from rorapp.helpers.cold.active_motion import get_defeated_measures
from rorapp.helpers.hot.active_motion import has_active_proposal
from rorapp.helpers.hot.consul_candidates import get_eligible_consul_pairs
from rorapp.helpers.cold.proposal_available import consular_election_proposal_available
from rorapp.models import Game, Senator
from rorapp.models.log import Log


class AutoAppointConsulsEffect(EffectBase):
    PRIORITY = 10

    @classmethod
    def validate(cls, game_state: GameStateSnapshot) -> bool:
        return (
            game_state.game.phase == Game.Phase.SENATE
            and game_state.game.sub_phase == Game.SubPhase.CONSULAR_ELECTION
            and not has_active_proposal(game_state.motions)
            and consular_election_proposal_available(game_state)
            and not any(
                s.has_status_item(Senator.StatusItem.UNANIMOUSLY_DEFEATED)
                for s in game_state.senators
            )
            and len(
                get_eligible_consul_pairs(
                    game_state.senators, game_state.defeated_measures
                )
            )
            == 1
        )

    @classmethod
    def execute(
        cls, game_id: int, snapshot: GameStateSnapshot, random_resolver: RandomResolver
    ) -> EffectResult:

        game = Game.objects.get(id=game_id)
        senators = list(Senator.objects.filter(game=game_id))
        pairs = get_eligible_consul_pairs(senators, get_defeated_measures(game))
        if len(pairs) != 1:
            return EffectResult(executed=False)

        consuls = pairs[0]
        for consul in consuls:
            consul.add_status_item(Senator.StatusItem.INCOMING_CONSUL)
            consul.save()

        Log.create_object(
            game_id,
            f"{consuls[0].display_name} and {consuls[1].display_name} were the only pair of candidates left, so they were automatically appointed Consuls.",
        )

        game.save()
        return EffectResult()
