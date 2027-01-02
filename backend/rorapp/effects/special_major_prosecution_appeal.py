from typing import Any, Dict, List

from rorapp.classes.game_effect_item import GameEffect
from rorapp.classes.random_resolver import RandomResolver
from rorapp.effects.meta.base import EffectBase, EffectResult
from rorapp.game_state.game_state_snapshot import GameStateSnapshot
from rorapp.helpers.cold.active_motion import get_voting_motion
from rorapp.helpers.cold.assassination_proposal_consequences import death_record
from rorapp.helpers.cold.kill_senator import CauseOfDeath, kill_senator
from rorapp.helpers.cold.special_major_prosecution import (
    censor_in_rome,
    conclude_special_major_prosecution,
    implicate_faction_members,
    log_no_heir,
)
from rorapp.helpers.hot.active_motion import (
    any_faction_called_to_vote,
    faction_is_called_to_vote,
    faction_is_done_voting,
    get_senator_with_role,
    has_active_proposal,
    senator_has_role_in_voting_motion,
)
from rorapp.helpers.hot.faction_senators import get_faction_senators
from rorapp.helpers.hot.game_data import get_senator_codes
from rorapp.helpers.hot.popular_appeal import (
    ACCUSED_FREED,
    ACCUSED_KILLED,
    popular_appeal_outcome,
)
from rorapp.helpers.hot.text import pluralize
from rorapp.models import Game, Log, Motion, Senator


class SpecialMajorProsecutionAppealEffect(EffectBase):
    PRIORITY = 10

    @classmethod
    def validate(cls, game_state: GameStateSnapshot) -> bool:
        if not (
            game_state.game.phase == Game.Phase.SENATE
            and game_state.game.sub_phase
            == Game.SubPhase.SPECIAL_MAJOR_PROSECUTION
            and has_active_proposal(game_state.motions)
        ):
            return False

        accused = get_senator_with_role(
            game_state.senators, game_state.motions, Motion.SenatorRole.ACCUSED
        )
        if (
            accused is None
            or not accused.alive
            or accused.faction is None
            or senator_has_role_in_voting_motion(
                game_state.motions, accused.id, Motion.SenatorRole.APPEALED_TO_PEOPLE
            )
        ):
            return False

        faction = accused.faction
        if faction_is_called_to_vote(game_state.motions, faction.id):
            return True

        # The presiding magistrate's own faction votes without being called
        holds_presiding_magistrate = any(
            s for s in get_faction_senators(game_state.senators, faction.id)
            if s.has_title(Senator.Title.PRESIDING_MAGISTRATE)
        )
        return (
            holds_presiding_magistrate
            and not faction_is_done_voting(game_state.motions, faction.id)
            and not any_faction_called_to_vote(game_state.motions)
        )

    @classmethod
    def execute(
        cls, game_id: int, snapshot: GameStateSnapshot, random_resolver: RandomResolver
    ) -> EffectResult:

        game = Game.objects.get(id=game_id)
        accused = get_senator_with_role(
            snapshot.senators, snapshot.motions, Motion.SenatorRole.ACCUSED
        )
        if accused is None:
            return EffectResult(executed=False)

        trial = game.current_prosecution
        if trial is None:
            return EffectResult(executed=False)
        target_popularity = trial["target_popularity"]

        roll = random_resolver.roll_dice(1) + random_resolver.roll_dice(1)
        result = (
            roll - target_popularity - game.count_effect(GameEffect.EVIL_OMENS)
        )
        outcome = popular_appeal_outcome(result)

        if outcome == ACCUSED_KILLED:
            cls._mob_kills_accused(
                game_id, accused, target_popularity, random_resolver
            )
        elif outcome == ACCUSED_FREED:
            cls._crowd_frees_accused(game_id, accused, result, random_resolver)
        else:
            cls._modify_votes(game_id, accused, int(outcome))

        return EffectResult()

    @classmethod
    def _mob_kills_accused(
        cls,
        game_id: int,
        accused: Senator,
        target_popularity: int,
        random_resolver: RandomResolver,
    ) -> None:

        Log.create_object(
            game_id,
            f"{accused.display_name} was forced to appeal to the people, but the mob turned on him. He was killed.",
        )

        faction_id = accused.faction_id
        deaths = [death_record(accused)]
        # An accused killed by the mob is considered to have been guilty (1.09.421)
        kill_senator(accused, CauseOfDeath.MOB, leave_heir=False)
        log_no_heir(game_id, accused)
        deaths += implicate_faction_members(
            game_id, faction_id, target_popularity, random_resolver
        )

        game = Game.objects.get(id=game_id)
        motion = get_voting_motion(game)
        if motion:
            motion.status = Motion.Status.ACCUSED_KILLED
            motion.save(update_fields=["status"])

        conclude_special_major_prosecution(game_id, deaths)

    @classmethod
    def _crowd_frees_accused(
        cls,
        game_id: int,
        accused: Senator,
        result: int,
        random_resolver: RandomResolver,
    ) -> None:

        Log.create_object(
            game_id,
            f"{accused.display_name} was forced to appeal to the people and was freed by the crowd.",
        )

        deaths: List[Dict[str, Any]] = []
        excess = result - 11
        if excess > 0:
            # Without a prosecutor, only the Censor is vulnerable to the mob (1.09.421)
            chits = set(random_resolver.draw_mortality_chits(excess))
            censor = censor_in_rome(game_id)
            if censor is not None and get_senator_codes(censor.code)[0] in chits:
                deaths.append(death_record(censor))
                kill_senator(censor, CauseOfDeath.MOB)

        game = Game.objects.get(id=game_id)
        motion = get_voting_motion(game)
        if motion:
            motion.status = Motion.Status.ACCUSED_FREED
            motion.save(update_fields=["status"])

        conclude_special_major_prosecution(game_id, deaths)

    @classmethod
    def _modify_votes(cls, game_id: int, accused: Senator, votes: int) -> None:

        if votes < 0:
            outcome = f"added {pluralize(abs(votes), 'Vote')} for conviction"
        elif votes > 0:
            outcome = f"added {pluralize(votes, 'Vote')} against conviction"
        else:
            outcome = "had no effect on the vote"

        # Store on the motion
        motion = Motion.objects.filter(
            game_id=game_id, status=Motion.Status.VOTING
        ).first()
        if motion:
            if votes < 0:
                motion.vote_modifiers["popular_appeal_yea"] = (
                    motion.vote_modifiers.get("popular_appeal_yea", 0)
                    + abs(votes)
                )
            elif votes > 0:
                motion.vote_modifiers["popular_appeal_nay"] = (
                    motion.vote_modifiers.get("popular_appeal_nay", 0) + votes
                )
            motion.add_senator_role(accused.id, Motion.SenatorRole.APPEALED_TO_PEOPLE)
            motion.save(update_fields=["vote_modifiers", "senator_roles"])

        Log.create_object(
            game_id,
            f"{accused.display_name} was forced to appeal to the people, which {outcome}.",
        )
