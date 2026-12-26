from typing import List

from rorapp.game_state.game_state_projection import GameStateProjection
from rorapp.helpers.hrao import highest_ranking_senator
from rorapp.helpers.text import pluralize, possessive
from rorapp.models import Game, Log, Motion, Senator
import rorapp.measures.meta.measure_available_reasons as R


def recompute_hrao(state: GameStateProjection) -> None:
    """Recalculate the HRAO title on projection senators."""
    eligible = [
        s
        for s in state.senators
        if s.faction_id and s.alive and s.location == "Rome"
    ]
    new_hrao = highest_ranking_senator(eligible)
    if not new_hrao:
        return
    for s in state.senators:
        if s.has_title(Senator.Title.HRAO) and s.id != new_hrao.id:
            s.remove_title(Senator.Title.HRAO)
    new_hrao.add_title(Senator.Title.HRAO)


def close_senate_for_departure(
    state: GameStateProjection, departing_senator: Senator
) -> None:
    """Handle presiding magistrate departure: remove PM title,
    recompute HRAO, close the senate, and log."""
    if not departing_senator.has_title(Senator.Title.PRESIDING_MAGISTRATE):
        return

    for senator in state.senators:
        if senator.has_title(Senator.Title.PRESIDING_MAGISTRATE):
            senator.remove_title(Senator.Title.PRESIDING_MAGISTRATE)

    state.log_messages.append(
        f"Following the departure of {departing_senator.display_name}, "
        f"the presiding magistrate, the Senate meeting has closed."
    )

    if departing_senator.has_title(Senator.Title.HRAO):
        recompute_hrao(state)
        new_hrao = next(
            (s for s in state.senators if s.has_title(Senator.Title.HRAO)),
            None,
        )
        if new_hrao:
            faction = next(
                (f for f in state.factions if f.id == new_hrao.faction_id),
                None,
            )
            if faction:
                state.log_messages.append(
                    f"{new_hrao.display_name} of {faction.display_name} became HRAO"
                )

    state.game.sub_phase = state.game.SubPhase.END


def prepare_prosecution_for_voting(
    game: Game, motion: Motion, parameters: dict
) -> None:
    """Shared setup for major and minor prosecution measures before voting.

    Sets ACCUSED status on the accused senator, CONSENT_REQUIRED on the
    prosecutor, adds senator roles to the motion, sets the accused's
    influence as nay vote modifier, and logs appropriately.
    """
    senators = list(Senator.objects.filter(game=game, alive=True))
    accused_id = parameters.get("accused")
    prosecutor_id = parameters.get("prosecutor")

    accused = next((s for s in senators if s.id == accused_id), None)
    prosecutor = next((s for s in senators if s.id == prosecutor_id), None)
    if not accused or not prosecutor:
        return

    accused.add_status_item(Senator.StatusItem.ACCUSED)
    accused.save()

    prosecutor.add_status_item(Senator.StatusItem.CONSENT_REQUIRED)
    prosecutor.save()

    motion.add_senator_role(accused.id, Motion.SenatorRole.ACCUSED)
    motion.add_senator_role(prosecutor.id, Motion.SenatorRole.CONSENT_REQUIRED)
    motion.save(update_fields=["senator_roles"])

    motion.vote_modifiers["accused_influence_nay"] = accused.influence
    motion.save(update_fields=["vote_modifiers"])

    last_log = Log.objects.filter(game=game).order_by("-id").first()
    if last_log:
        last_log.text += (
            f" {prosecutor.display_name} must consent to serve as prosecutor."
        )
        last_log.save()

    if accused.influence > 0:
        Log.create_object(
            game.id,
            f"{possessive(accused.display_name)} influence adds "
            f"{pluralize(accused.influence, 'vote')} against the conviction.",
        )


def commander_ineligibility_reasons(
    senator: Senator,
    master_of_horse_exists: bool,
    field_consul_in_rome: bool,
) -> List[str]:
    """Return reasons a senator cannot be selected as a military commander.

    Shared by DeployForcesMeasure and ReplaceProconsulMeasure.
    """
    reasons: List[str] = []
    if senator.location != "Rome":
        reasons.append(R.NOT_IN_ROME)
    is_consul_or_dictator = (
        senator.has_title(Senator.Title.ROME_CONSUL)
        or senator.has_title(Senator.Title.FIELD_CONSUL)
        or senator.has_title(Senator.Title.DICTATOR)
    )
    if not is_consul_or_dictator:
        reasons.append(R.NOT_CONSUL_OR_DICTATOR)
    if senator.has_title(Senator.Title.DICTATOR) and not master_of_horse_exists:
        reasons.append(R.NO_MASTER_OF_HORSE)
    if senator.has_title(Senator.Title.ROME_CONSUL) and field_consul_in_rome:
        reasons.append(R.FIELD_CONSUL_MUST_DEPLOY_FIRST)
    return reasons
