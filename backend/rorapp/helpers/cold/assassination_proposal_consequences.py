from typing import Any, Dict, List

from rorapp.helpers.cold.active_motion import get_voting_motion, has_active_proposal
from rorapp.helpers.cold.clear_proposal_state import clear_proposal_state
from rorapp.helpers.cold.suspended_proposal import record_suspended_deaths
from rorapp.helpers.cold.transfer_power_consuls import continue_without_consuls
from rorapp.models import Game, Measure, Motion, Senator


def death_record(senator: Senator) -> Dict[str, Any]:
    """
    Capture the role a senator holds in the proposal before he dies.

    During a suspension the SUSPENDED motion retains the original senator_roles,
    so we check only that motion — the VOTING motion belongs to the interrupting
    prosecution and must not influence the suspended proposal's outcome.
    """

    game = Game.objects.get(id=senator.game_id)
    stash = game.suspended_proposal or {}

    # During a suspension, deaths are stashed and settled when the suspended
    # motion is restored.  Check only the SUSPENDED motion so that senators
    # named in the prosecution don't appear named in the original proposal.
    target_status = Motion.Status.SUSPENDED if stash else Motion.Status.VOTING

    named = False
    for motion in Motion.objects.filter(
        game_id=senator.game_id, status=target_status
    ):
        if motion.has_senator_role(
            senator.id, Motion.SenatorRole.NAMED_IN_PROPOSAL
        ):
            named = True
            break

    status_items = stash.get("senators", {}).get(str(senator.id), senator.status_items)

    return {
        "senator_id": senator.id,
        "named_in_proposal": named,
        "was_censor": senator.has_title(Senator.Title.CENSOR),
        "was_incoming_consul": Senator.StatusItem.INCOMING_CONSUL.value in status_items,
    }


def apply_proposal_consequences(game_id: int, deaths: List[Dict[str, Any]]) -> None:
    """
    Apply the consequence of each senator killed mid-vote, based on the role he
    held in the current proposal and the interrupted sub_phase. Deaths during a
    suspension are settled when the proposal returns to the floor (1.09.74).

    The game's interrupted_sub_phase is used rather than parsing proposal strings.
    """

    if record_suspended_deaths(game_id, deaths):
        return

    game = Game.objects.get(id=game_id)
    for death in deaths:
        _settle(game, death)
        game.refresh_from_db()


def _settle(game: Game, death: Dict[str, Any]) -> None:

    sub_phase = game.interrupted_sub_phase

    # §1.09.721: If the Censor dies during the Prosecution step, the current
    # Prosecution is cancelled and no more Prosecutions are possible.
    if death["was_censor"] and sub_phase == Game.SubPhase.PROSECUTION:
        clear_proposal_state(game.id)
        game.refresh_from_db()
        game.prosecutions_remaining = 0
        game.save()
        return

    if (
        death.get("was_incoming_consul")
        and sub_phase == Game.SubPhase.CONSULAR_ELECTION
        and not any(
            s.has_status_item(Senator.StatusItem.INCOMING_CONSUL)
            for s in Senator.objects.filter(game=game, alive=True)
        )
    ):
        continue_without_consuls(game.id)
        return

    if (
        not has_active_proposal(game)
        and game.sub_phase != Game.SubPhase.DICTATOR_APPOINTMENT
    ):
        return
    if not death["named_in_proposal"]:
        return

    if sub_phase == Game.SubPhase.PROSECUTION:
        # Cancel prosecution; it still counts toward the Censor's limit
        clear_proposal_state(game.id)
        game.refresh_from_db()
        game.prosecutions_remaining -= 1
        game.save()

    elif sub_phase in (
        Game.SubPhase.CONSULAR_ELECTION,
        Game.SubPhase.CENSOR_ELECTION,
        Game.SubPhase.DICTATOR_ELECTION,
        Game.SubPhase.GOVERNOR_ELECTIONS,
    ):
        # Cancel proposal — PM can re-propose with a different nominee
        clear_proposal_state(game.id)

    elif sub_phase == Game.SubPhase.OTHER_BUSINESS:
        motion = get_voting_motion(game)
        measure_types = set(
            motion.measures.values_list("type", flat=True)
        ) if motion else set()

        if Measure.Type.PASS_LAND_BILL in measure_types or Measure.Type.REPEAL_LAND_BILL in measure_types:
            # Land Bill vote is never cancelled by the death of a named senator
            pass
        elif Measure.Type.AWARD_CONCESSION in measure_types:
            # Concession award: once per turn, cannot be re-proposed
            if motion:
                motion.status = Motion.Status.INVALIDATED
                motion.save(update_fields=["status"])
            clear_proposal_state(game.id)
        else:
            # Deploy forces / replace proconsul: PM can re-propose
            clear_proposal_state(game.id)
