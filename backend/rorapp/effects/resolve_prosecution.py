import math

from rorapp.classes.concession import Concession
from rorapp.classes.random_resolver import RandomResolver
from rorapp.effects.helpers.cold.motion_result import log_motion_result
from rorapp.effects.meta.base import EffectBase, EffectResult
from rorapp.game_state.game_state_snapshot import GameStateSnapshot
from rorapp.helpers.cold.active_motion import get_voting_motion
from rorapp.helpers.cold.finish_prosecution import finish_prosecution
from rorapp.helpers.cold.kill_senator import kill_senator
from rorapp.helpers.hot.active_motion import (
    all_factions_done_voting,
    get_senator_with_role,
    motion_has_any_measure_type,
)
from rorapp.helpers.hot.active_motion import get_voting_motion as snapshot_voting_motion
from rorapp.helpers.hot.text import format_list
from rorapp.models import Game, Log, Measure, Motion, Senator


class ResolveProsecutionEffect(EffectBase):
    PRIORITY = 10

    @classmethod
    def validate(cls, game_state: GameStateSnapshot) -> bool:
        if not (
            game_state.game.phase == Game.Phase.SENATE
            and game_state.game.sub_phase == Game.SubPhase.PROSECUTION
            and all_factions_done_voting(game_state.motions, game_state.factions)
        ):
            return False
        motion = snapshot_voting_motion(game_state.motions)
        if not motion or not motion_has_any_measure_type(
            motion, [Measure.Type.MAJOR_PROSECUTION, Measure.Type.MINOR_PROSECUTION]
        ):
            return False

        return all(
            get_senator_with_role(game_state.senators, game_state.motions, role)
            is not None
            for role in (Motion.SenatorRole.ACCUSED, Motion.SenatorRole.PROSECUTOR)
        )

    @classmethod
    def execute(
        cls, game_id: int, snapshot: GameStateSnapshot, random_resolver: RandomResolver
    ) -> EffectResult:

        game = Game.objects.get(id=game_id)
        motion = get_voting_motion(game)
        if not motion:
            return EffectResult(executed=False)

        measure = motion.measures.first()
        is_major = (
            measure is not None
            and measure.type == Measure.Type.MAJOR_PROSECUTION
        )
        senators = Senator.objects.filter(game=game_id)
        accused = senators.filter(
            id=motion.get_senator_id_with_role(Motion.SenatorRole.ACCUSED)
        ).first()
        prosecutor = senators.filter(
            id=motion.get_senator_id_with_role(Motion.SenatorRole.PROSECUTOR)
        ).first()

        if not accused or not prosecutor:
            return EffectResult(executed=False)

        accused_had_prior_consul = accused.has_title(Senator.Title.PRIOR_CONSUL)
        accused_influence_before = accused.influence

        if motion.votes_yea > motion.votes_nay:
            # Guilty
            if is_major:
                if accused.alive:
                    kill_senator(accused)
                prosecutor = Senator.objects.get(id=prosecutor.id)
                if accused_had_prior_consul:
                    prosecutor.add_title(Senator.Title.PRIOR_CONSUL)
                prosecutor.influence += math.ceil(accused_influence_before / 2)
                prosecutor.save()
                if accused_had_prior_consul:
                    verdict_text = f"{accused.display_name} was found guilty of major corruption and executed. {prosecutor.display_name} gained Prior Consul status and {math.ceil(accused_influence_before / 2)} Influence."
                else:
                    verdict_text = f"{accused.display_name} was found guilty of major corruption and executed. {prosecutor.display_name} gained {math.ceil(accused_influence_before / 2)} Influence."
                Log.create_object(game_id=game.id, text=verdict_text)
            else:
                accused = Senator.objects.get(id=accused.id)
                accused.change_popularity(-5)
                influence_lost = min(5, accused.influence)
                accused.influence = max(0, accused.influence - 5)
                accused.remove_title(Senator.Title.PRIOR_CONSUL)
                concessions_taken = accused.get_concessions()
                for c in concessions_taken:
                    game.add_concession(c)
                accused.clear_concessions()
                accused.clear_corrupt_concessions()
                accused.save()
                game.save()

                prosecutor = Senator.objects.get(id=prosecutor.id)
                if accused_had_prior_consul:
                    prosecutor.add_title(Senator.Title.PRIOR_CONSUL)
                prosecutor.influence += math.ceil(influence_lost / 2)
                prosecutor.save()

                losses = []
                if influence_lost > 0:
                    losses.append(f"{influence_lost} Influence")
                losses.append("5 Popularity")
                if accused_had_prior_consul:
                    losses.append("Prior Consul status")
                if concessions_taken:
                    n = len(concessions_taken)
                    losses.append(f"{n} Concession{'s' if n > 1 else ''}")
                gained_pc = (
                    " gained Prior Consul status and"
                    if accused_had_prior_consul
                    else " gained"
                )
                Log.create_object(
                    game_id=game.id,
                    text=f"{accused.display_name} was found guilty of minor corruption, losing {format_list(losses)}. {prosecutor.display_name}{gained_pc} {math.ceil(influence_lost / 2)} Influence.",
                )
                if concessions_taken:
                    n = len(concessions_taken)
                    if n == 1:
                        concession_log = f"The conviction of {accused.display_name} has made the {concessions_taken[0].display_name} Concession available."
                    else:
                        concession_log = f"The conviction of {accused.display_name} has made the {format_list([c.display_name for c in concessions_taken])} Concessions available."
                    Log.create_object(game_id=game.id, text=concession_log)

            cls._update_motion_status(game_id, Motion.Status.ACCUSED_KILLED)
            finish_prosecution(game_id, is_major, guilty=True)

        else:
            # Not guilty
            reason = measure.parameters.get("reason", "") if measure else ""
            if reason.startswith("corruption via ") and reason.endswith(" Concession"):
                concession = Concession(reason[len("corruption via ") : -len(" Concession")])
                accused.remove_corrupt_concession(concession)
                accused.save()
            log_motion_result(game, passed=False)
            game.save()
            cls._update_motion_status(game_id, Motion.Status.ACCUSED_FREED)
            finish_prosecution(game_id, is_major, guilty=False)

        return EffectResult()

    @classmethod
    def _update_motion_status(cls, game_id: int, status: str) -> None:
        motion = Motion.objects.filter(
            game_id=game_id, status=Motion.Status.VOTING
        ).first()
        if motion:
            motion.status = status
            motion.save(update_fields=["status"])
