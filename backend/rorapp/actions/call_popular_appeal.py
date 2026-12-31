import math
from typing import Any, Dict, List, Optional

from rorapp.actions.meta.base import ActionBase, ExecutionResult
from rorapp.classes.game_effect_item import GameEffect
from rorapp.classes.random_resolver import RandomResolver
from rorapp.game_state.game_state_snapshot import GameStateSnapshot
from rorapp.helpers.cold.active_motion import (
    get_voting_motion as get_voting_motion_cold,
)
from rorapp.helpers.cold.finish_prosecution import finish_prosecution
from rorapp.helpers.cold.kill_senator import CauseOfDeath, kill_senator, kill_senators
from rorapp.helpers.cold.special_major_prosecution import censor_in_rome
from rorapp.helpers.hot.active_motion import (
    faction_is_called_to_vote,
    get_voting_motion,
    motion_has_any_measure_type,
)
from rorapp.helpers.hot.faction_senators import get_faction_senators
from rorapp.helpers.hot.game_data import get_senator_codes
from rorapp.helpers.hot.popular_appeal import (
    ACCUSED_FREED,
    ACCUSED_KILLED,
    popular_appeal_outcome,
)
from rorapp.helpers.hot.text import pluralize
from rorapp.models import AvailableAction, Faction, Game, Log, Measure, Motion, Senator


class CallPopularAppealAction(ActionBase):
    NAME = "Call Popular Appeal"
    POSITION = 0

    @classmethod
    def is_allowed(
        cls, game_state: GameStateSnapshot, faction_id: int
    ) -> Optional[Faction]:

        faction = game_state.get_faction(faction_id)
        if not faction:
            return None

        motion = get_voting_motion(game_state.motions)
        has_prosecution = motion is not None and motion_has_any_measure_type(
            motion,
            [Measure.Type.MAJOR_PROSECUTION, Measure.Type.MINOR_PROSECUTION, Measure.Type.SPECIAL_MAJOR_PROSECUTION],
        )
        if (
            game_state.game.phase == Game.Phase.SENATE
            and game_state.game.sub_phase == Game.SubPhase.PROSECUTION
            and motion is not None
            and has_prosecution
            and faction_is_called_to_vote(game_state.motions, faction.id)
            and any(
                s
                for s in get_faction_senators(game_state.senators, faction.id)
                if motion.has_senator_role(s.id, Motion.SenatorRole.ACCUSED)
                and not motion.has_senator_role(
                    s.id, Motion.SenatorRole.APPEALED_TO_PEOPLE
                )
            )
        ):
            return faction
        return None

    @classmethod
    def get_schema(
        cls, snapshot: GameStateSnapshot, faction: Faction
    ) -> List[AvailableAction]:

        return [
            AvailableAction(
                game=snapshot.game,
                faction=faction,
                base_name=cls.NAME,
                position=cls.POSITION,
                field_descriptors=[],
            )
        ]

    @classmethod
    def execute(
        cls,
        game_id: int,
        faction_id: int,
        snapshot: GameStateSnapshot,
        selection: Dict[str, Any],
        random_resolver: RandomResolver,
    ) -> ExecutionResult:

        game = Game.objects.get(id=game_id)
        motion = get_voting_motion_cold(game)
        if motion is None:
            return ExecutionResult(False, "No prosecution in progress.")
        senators = Senator.objects.filter(game=game_id)
        accused = senators.filter(
            id=motion.get_senator_id_with_role(Motion.SenatorRole.ACCUSED)
        ).first()
        prosecutor = senators.filter(
            id=motion.get_senator_id_with_role(Motion.SenatorRole.PROSECUTOR)
        ).first()
        if not accused or not prosecutor:
            return ExecutionResult(False, "No prosecution in progress.")

        is_major = motion.measures.filter(type=Measure.Type.MAJOR_PROSECUTION).exists()

        # Roll 2d6 + popularity
        evil_omens_level = game.count_effect(GameEffect.EVIL_OMENS)
        roll = random_resolver.roll_dice(1) + random_resolver.roll_dice(1)
        result = roll + accused.popularity - evil_omens_level
        table_value = popular_appeal_outcome(result)

        if table_value == ACCUSED_KILLED:
            Log.create_object(
                game_id,
                f"{accused.display_name} called a Popular Appeal but the mob turned on him.",
            )

            accused_had_prior_consul = accused.has_title(Senator.Title.PRIOR_CONSUL)
            accused_influence_before = accused.influence
            kill_senator(accused, CauseOfDeath.MOB)

            prosecutor = Senator.objects.get(id=prosecutor.id)
            if accused_had_prior_consul:
                prosecutor.add_title(Senator.Title.PRIOR_CONSUL)
            prosecutor.influence += math.ceil(accused_influence_before / 2)
            prosecutor.save()

            motion.status = Motion.Status.ACCUSED_KILLED
            motion.save(update_fields=["status"])

            finish_prosecution(game_id, is_major, guilty=True)

        elif table_value == ACCUSED_FREED:
            Log.create_object(
                game_id,
                f"{accused.display_name} called a Popular Appeal and was freed by the crowd.",
            )

            # Mortality chits for each point exceeding 11
            excess = result - 11
            if excess > 0:
                chits = set(random_resolver.draw_mortality_chits(excess))
                victims = [
                    senator
                    for senator in (censor_in_rome(game_id), prosecutor)
                    if senator is not None
                    and senator.alive
                    and get_senator_codes(senator.code)[0] in chits
                ]
                kill_senators(victims, CauseOfDeath.MOB)

            motion.status = Motion.Status.ACCUSED_FREED
            motion.save(update_fields=["status"])

            finish_prosecution(game_id, is_major, guilty=False)

        else:
            # Numeric vote modifier - leave resolution to ResolveProsecutionEffect
            vote_modifier = int(table_value)
            if vote_modifier < 0:
                direction = f"adding {pluralize(abs(vote_modifier), 'Vote')} for conviction"
            elif vote_modifier > 0:
                direction = f"adding {pluralize(vote_modifier, 'Vote')} against conviction"
            else:
                direction = "which had no effect on the vote"

            if vote_modifier < 0:
                motion.vote_modifiers["popular_appeal_yea"] = motion.vote_modifiers.get(
                    "popular_appeal_yea", 0
                ) + abs(vote_modifier)
            elif vote_modifier > 0:
                motion.vote_modifiers["popular_appeal_nay"] = (
                    motion.vote_modifiers.get("popular_appeal_nay", 0) + vote_modifier
                )
            motion.add_senator_role(accused.id, Motion.SenatorRole.APPEALED_TO_PEOPLE)
            motion.save(update_fields=["vote_modifiers", "senator_roles"])

            Log.create_object(
                game_id,
                f"{accused.display_name} called a Popular Appeal, {direction}.",
            )

        return ExecutionResult(True)
