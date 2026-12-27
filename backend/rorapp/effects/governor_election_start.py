from rorapp.classes.faction_status_item import FactionStatusItem
from rorapp.classes.random_resolver import RandomResolver
from rorapp.effects.meta.base import EffectBase, EffectResult
from rorapp.game_state.game_state_snapshot import GameStateSnapshot
from rorapp.helpers.hot.active_motion import has_active_proposal
from rorapp.helpers.hot.governor_election import governor_candidates, open_governorships
from rorapp.models import Game


class GovernorElectionStartEffect(EffectBase):
    PRIORITY = 10

    @classmethod
    def validate(cls, game_state: GameStateSnapshot) -> bool:
        # Elections for all open governorships are conducted immediately after
        # prosecutions and before conducting other business (1.09.5)
        return (
            game_state.game.phase == Game.Phase.SENATE
            and game_state.game.sub_phase == Game.SubPhase.OTHER_BUSINESS
            and not has_active_proposal(game_state.motions)
            and not any(
                f.has_status_item(FactionStatusItem.CALLED_TO_VOTE)
                for f in game_state.factions
            )
            and bool(
                open_governorships(
                    game_state.provinces,
                    governor_candidates(game_state.senators),
                    game_state.defeated_measures,
                )
            )
        )

    @classmethod
    def execute(
        cls, game_id: int, snapshot: GameStateSnapshot, random_resolver: RandomResolver
    ) -> EffectResult:
        game = Game.objects.get(id=game_id)
        game.sub_phase = Game.SubPhase.GOVERNOR_ELECTIONS
        game.save()
        return EffectResult()
