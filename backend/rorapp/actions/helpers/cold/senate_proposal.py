from rorapp.actions.helpers.hot.proposal_available import (
    deploying_forces_proposal_available,
)
from rorapp.helpers.cold.active_motion import has_active_proposal
from rorapp.helpers.cold.proposal_available import (
    awarding_concession_proposal_available,
    censor_election_proposal_available,
    consul_for_life_proposal_available,
    consular_election_proposal_available,
    dictator_election_proposal_available,
    disbanding_forces_proposal_available,
    governor_election_proposal_available,
    land_bill_proposal_available,
    recalling_forces_proposal_available,
    reinforcing_proconsul_proposal_available,
    replacing_proconsul_proposal_available,
    rhodian_alliance_rejection_proposal_available,
)
from rorapp.measures.helpers.cold.proposal_available import (
    land_bill_repeal_proposal_available,
    raising_forces_proposal_available,
)
from rorapp.models import Game, Senator


def senate_open_for_proposals(game_state, *sub_phases) -> bool:
    return (
        game_state.game.phase == Game.Phase.SENATE
        and game_state.game.sub_phase in sub_phases
        and not has_active_proposal(game_state.game)
    )


def any_proposal_available(game_state) -> bool:
    sub_phase = game_state.game.sub_phase

    if sub_phase == Game.SubPhase.CONSULAR_ELECTION:
        return consular_election_proposal_available(game_state)

    if sub_phase == Game.SubPhase.CENSOR_ELECTION:
        return censor_election_proposal_available(
            game_state
        ) or consul_for_life_proposal_available(game_state)

    if sub_phase == Game.SubPhase.DICTATOR_ELECTION:
        return dictator_election_proposal_available(
            game_state
        ) or consul_for_life_proposal_available(game_state)

    if sub_phase == Game.SubPhase.GOVERNOR_ELECTIONS:
        return governor_election_proposal_available(game_state)

    if sub_phase == Game.SubPhase.OTHER_BUSINESS:
        return (
            consul_for_life_proposal_available(game_state)
            or awarding_concession_proposal_available(game_state)
            or land_bill_proposal_available(game_state)
            or land_bill_repeal_proposal_available(game_state)
            or raising_forces_proposal_available(game_state)
            or disbanding_forces_proposal_available(game_state)
            or deploying_forces_proposal_available(game_state)
            or recalling_forces_proposal_available(game_state)
            or reinforcing_proconsul_proposal_available(game_state)
            or replacing_proconsul_proposal_available(game_state)
            or rhodian_alliance_rejection_proposal_available(game_state)
        )

    return False


def faction_can_propose(game_state, faction) -> bool:
    if any(
        s.has_status_item(Senator.StatusItem.UNANIMOUSLY_DEFEATED)
        for s in game_state.senators
    ):
        return False
    return any(
        s
        for s in game_state.senators
        if s.faction
        and s.faction.id == faction.id
        and s.has_title(Senator.Title.PRESIDING_MAGISTRATE)
    )
