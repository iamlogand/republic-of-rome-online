import math
from typing import Any, Dict, Optional, List
from rorapp.actions.meta.base import ActionBase
from rorapp.classes.game_effect_item import GameEffect
from rorapp.helpers.game_data import get_senator_codes
from rorapp.actions.meta.execution_result import ExecutionResult
from rorapp.classes.random_resolver import RandomResolver
from rorapp.classes.faction_status_item import FactionStatusItem
from rorapp.game_state.game_state_live import GameStateLive
from rorapp.game_state.game_state_snapshot import GameStateSnapshot
from rorapp.helpers.active_motion import get_voting_motion, has_active_proposal
from rorapp.helpers.finish_prosecution import finish_prosecution
from rorapp.helpers.kill_senator import CauseOfDeath, kill_senator, kill_senators
from rorapp.helpers.popular_appeal import (
    ACCUSED_FREED,
    ACCUSED_KILLED,
    popular_appeal_outcome,
)
from rorapp.helpers.special_major_prosecution import censor_in_rome
from rorapp.helpers.text import pluralize
from rorapp.models import AvailableAction, Faction, Game, Measure, Motion, Senator, Log


class CallPopularAppealAction(ActionBase):
    NAME = "Call popular appeal"
    POSITION = 0

    @classmethod
    def is_allowed(
        cls, game_state: GameStateLive | GameStateSnapshot, faction_id: int
    ) -> Optional[Faction]:

        faction = game_state.get_faction(faction_id)
        if not faction:
            return None

        motion = get_voting_motion(game_state.game)
        has_prosecution = motion is not None and motion.measures.filter(
            type__in=[Measure.Type.MAJOR_PROSECUTION, Measure.Type.MINOR_PROSECUTION, Measure.Type.SPECIAL_MAJOR_PROSECUTION]
        ).exists()
        if (
            game_state.game.phase == Game.Phase.SENATE
            and game_state.game.sub_phase == Game.SubPhase.PROSECUTION
            and has_active_proposal(game_state.game)
            and has_prosecution
            and faction.has_status_item(FactionStatusItem.CALLED_TO_VOTE)
            and any(
                s
                for s in game_state.senators
                if s.faction
                and s.faction.id == faction.id
                and s.has_status_item(Senator.StatusItem.ACCUSED)
                and not s.has_status_item(Senator.StatusItem.APPEALED_TO_PEOPLE)
            )
        ):
            return faction
        return None

    @classmethod
    def get_schema(
        cls, snapshot: GameStateSnapshot, faction_id: int
    ) -> List[AvailableAction]:

        faction = cls.is_allowed(snapshot, faction_id)
        if faction:
            return [
                AvailableAction.objects.create(
                    game=snapshot.game,
                    faction=faction,
                    base_name=cls.NAME,
                    position=cls.POSITION,
                    field_descriptors=[],
                )
            ]
        return []

    @classmethod
    def execute(
        cls,
        game_id: int,
        faction_id: int,
        selection: Dict[str, Any],
        random_resolver: RandomResolver,
    ) -> ExecutionResult:

        game = Game.objects.get(id=game_id)
        senators = Senator.objects.filter(game=game_id)
        accused = next(
            (s for s in senators if s.has_status_item(Senator.StatusItem.ACCUSED)), None
        )
        prosecutor = next(
            (s for s in senators if s.has_status_item(Senator.StatusItem.PROSECUTOR)),
            None,
        )
        if not accused or not prosecutor:
            return ExecutionResult(False, "No prosecution in progress.")

        motion = get_voting_motion(game)
        is_major = motion is not None and motion.measures.filter(type=Measure.Type.MAJOR_PROSECUTION).exists()

        # Roll 2d6 + popularity
        evil_omens_level = game.count_effect(GameEffect.EVIL_OMENS)
        roll = random_resolver.roll_dice(1) + random_resolver.roll_dice(1)
        result = roll + accused.popularity - evil_omens_level
        table_value = popular_appeal_outcome(result)

        if table_value == ACCUSED_KILLED:
            Log.create_object(
                game_id,
                f"{accused.display_name} called a popular appeal but the mob turned on him.",
            )

            accused_had_prior_consul = accused.has_title(Senator.Title.PRIOR_CONSUL)
            accused_influence_before = accused.influence
            kill_senator(accused, CauseOfDeath.MOB)

            prosecutor = Senator.objects.get(id=prosecutor.id)
            if accused_had_prior_consul:
                prosecutor.add_title(Senator.Title.PRIOR_CONSUL)
            prosecutor.influence += math.ceil(accused_influence_before / 2)
            prosecutor.save()

            # Update motion status
            motion = Motion.objects.filter(
                game_id=game_id, status=Motion.Status.VOTING
            ).first()
            if motion:
                motion.status = Motion.Status.ACCUSED_KILLED
                motion.save(update_fields=["status"])

            # All factions mark DONE so finish_prosecution can fire
            all_factions = list(Faction.objects.filter(game=game_id))
            for f in all_factions:
                f.add_status_item(FactionStatusItem.DONE)
            Faction.objects.bulk_update(all_factions, ["status_items"])

            finish_prosecution(game_id, is_major, guilty=True)

        elif table_value == ACCUSED_FREED:
            Log.create_object(
                game_id,
                f"{accused.display_name} called a popular appeal and was freed by the crowd.",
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

            # Update motion status
            motion = Motion.objects.filter(
                game_id=game_id, status=Motion.Status.VOTING
            ).first()
            if motion:
                motion.status = Motion.Status.ACCUSED_FREED
                motion.save(update_fields=["status"])

            # All factions mark DONE
            all_factions = list(Faction.objects.filter(game=game_id))
            for f in all_factions:
                f.add_status_item(FactionStatusItem.DONE)
            Faction.objects.bulk_update(all_factions, ["status_items"])

            finish_prosecution(game_id, is_major, guilty=False)

        else:
            # Numeric vote modifier - leave resolution to ResolveProsecutionEffect
            vote_modifier = int(table_value)
            if vote_modifier < 0:
                direction = f"adding {pluralize(abs(vote_modifier), 'vote')} for conviction"
            elif vote_modifier > 0:
                direction = f"adding {pluralize(vote_modifier, 'vote')} against conviction"
            else:
                direction = "which had no effect on the vote"

            # Store on the motion
            motion = Motion.objects.filter(
                game_id=game_id, status=Motion.Status.VOTING
            ).first()
            if motion:
                if vote_modifier < 0:
                    motion.vote_modifiers["popular_appeal_yea"] = (
                        motion.vote_modifiers.get("popular_appeal_yea", 0)
                        + abs(vote_modifier)
                    )
                elif vote_modifier > 0:
                    motion.vote_modifiers["popular_appeal_nay"] = (
                        motion.vote_modifiers.get("popular_appeal_nay", 0)
                        + vote_modifier
                    )
                motion.save(update_fields=["vote_modifiers"])

            accused.add_status_item(Senator.StatusItem.APPEALED_TO_PEOPLE)
            accused.save()

            Log.create_object(
                game_id,
                f"{accused.display_name} called a popular appeal, {direction}.",
            )

        return ExecutionResult(True)
