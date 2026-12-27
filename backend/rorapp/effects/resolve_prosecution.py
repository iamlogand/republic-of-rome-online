import math
from rorapp.classes.concession import Concession
from rorapp.classes.random_resolver import RandomResolver
from rorapp.classes.faction_status_item import FactionStatusItem
from rorapp.effects.meta.base import EffectBase, EffectResult
from rorapp.game_state.game_state_snapshot import GameStateSnapshot
from rorapp.helpers.cold.active_motion import get_voting_motion
from rorapp.helpers.cold.finish_prosecution import finish_prosecution
from rorapp.helpers.cold.kill_senator import kill_senator
from rorapp.effects.helpers.cold.motion_result import log_motion_result
from rorapp.helpers.hot.text import format_list
from rorapp.models import Game, Log, Measure, Motion, Senator


class ResolveProsecutionEffect(EffectBase):
    PRIORITY = 10

    @classmethod
    def validate(cls, game_state: GameStateSnapshot) -> bool:
        if not (
            game_state.game.phase == Game.Phase.SENATE
            and game_state.game.sub_phase == Game.SubPhase.PROSECUTION
            and all(
                f.has_status_item(FactionStatusItem.DONE) for f in game_state.factions
            )
        ):
            return False
        motion = Motion.objects.filter(
            game=game_state.game, status=Motion.Status.VOTING
        ).first()
        if not motion:
            return False
        if not motion.measures.filter(
            type__in=[
                Measure.Type.MAJOR_PROSECUTION,
                Measure.Type.MINOR_PROSECUTION,
            ]
        ).exists():
            return False

        has_accused = any(
            s.has_status_item(Senator.StatusItem.ACCUSED)
            for s in game_state.senators
        )
        has_prosecutor = any(
            s.has_status_item(Senator.StatusItem.PROSECUTOR)
            for s in game_state.senators
        )
        return has_accused and has_prosecutor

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
        accused = next(
            (s for s in senators if s.has_status_item(Senator.StatusItem.ACCUSED)), None
        )
        prosecutor = next(
            (s for s in senators if s.has_status_item(Senator.StatusItem.PROSECUTOR)),
            None,
        )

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
                    verdict_text = f"{accused.display_name} was found guilty of major corruption and executed. {prosecutor.display_name} gained prior consul status and {math.ceil(accused_influence_before / 2)} influence."
                else:
                    verdict_text = f"{accused.display_name} was found guilty of major corruption and executed. {prosecutor.display_name} gained {math.ceil(accused_influence_before / 2)} influence."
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
                    losses.append(f"{influence_lost} influence")
                losses.append("5 popularity")
                if accused_had_prior_consul:
                    losses.append("prior consul status")
                if concessions_taken:
                    n = len(concessions_taken)
                    losses.append(f"{n} concession{'s' if n > 1 else ''}")
                gained_pc = (
                    " gained prior consul status and"
                    if accused_had_prior_consul
                    else " gained"
                )
                Log.create_object(
                    game_id=game.id,
                    text=f"{accused.display_name} was found guilty of minor corruption, losing {format_list(losses)}. {prosecutor.display_name}{gained_pc} {math.ceil(influence_lost / 2)} influence.",
                )
                if concessions_taken:
                    n = len(concessions_taken)
                    if n == 1:
                        concession_log = f"The conviction of {accused.display_name} has made the {concessions_taken[0].value} concession available."
                    else:
                        concession_log = f"The conviction of {accused.display_name} has made the {format_list([c.value for c in concessions_taken])} concessions available."
                    Log.create_object(game_id=game.id, text=concession_log)

            cls._update_motion_status(game_id, Motion.Status.ACCUSED_KILLED)
            finish_prosecution(game_id, is_major, guilty=True)

        else:
            # Not guilty
            reason = measure.parameters.get("reason", "") if measure else ""
            if reason.startswith("corruption via ") and reason.endswith(" concession"):
                concession = Concession(reason[len("corruption via ") : -len(" concession")])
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

