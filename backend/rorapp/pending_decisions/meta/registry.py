from typing import List, Type

from rorapp.pending_decisions import *
from rorapp.pending_decisions.meta.base import PendingDecisionBase

pending_decision_registry: List[Type[PendingDecisionBase]] = [
    # Senate consent (PRIORITY 0) — ordered to match _determine_consent_type precedence
    GovernorshipConsentPendingDecision,
    ProsecutorRoleConsentPendingDecision,
    LandBillSponsorshipConsentPendingDecision,
    RiskyCommandConsentPendingDecision,
    # Senate — unanimous defeat (PRIORITY 1)
    ResolveUnanimousDefeatPendingDecision,
    # Senate — installation (PRIORITY 5)
    AssignConsularOfficesPendingDecision,
    SelectConsularOfficePendingDecision,
    AppointMasterOfHorsePendingDecision,
    AppointDictatorPendingDecision,
    # Senate — proposals (PRIORITY 10)
    NominateConsulsPendingDecision,
    NominateCensorPendingDecision,
    NominateDictatorPendingDecision,
    NominateGovernorsPendingDecision,
    ProposeProsecutionPendingDecision,
    RaiseProposalPendingDecision,
    # Senate — voting (PRIORITY 15)
    CastVotePendingDecision,
    CallFactionToVotePendingDecision,
    # Senate — close (PRIORITY 20)
    InitiateDictatorElectionPendingDecision,
    CloseGovernorElectionsPendingDecision,
    CloseProsecutionsPendingDecision,
    CloseSenatePendingDecision,
    # Senate — special (PRIORITY 50)
    PlaySecretBodyguardPendingDecision,
    SenateRepopulationPendingDecision,
    ResolveNewAlliancePendingDecision,
    # Forum phase (PRIORITY 50)
    ForumChooseFactionLeaderPendingDecision,
    AttemptPersuasionPendingDecision,
    ContinuePersuasionPendingDecision,
    CounterBribePendingDecision,
    AttractKnightPendingDecision,
    SponsorGamesPendingDecision,
    BidForInitiativePendingDecision,
    PayForInitiativePendingDecision,
    ResolveStormAtSeaPendingDecision,
    SelectEnemyLeaderToDiePendingDecision,
    # Population phase (PRIORITY 50)
    StateOfRepublicSpeechPendingDecision,
    # Combat phase (PRIORITY 50) — land battle before preferred attacker
    DecideLandBattlePendingDecision,
    SelectPreferredAttackerPendingDecision,
    # Revenue phase (PRIORITY 50)
    ReleaseRebelLegionsPendingDecision,
    DisbandReleasedLegionsPendingDecision,
    FinishRedistributionPendingDecision,
    # Initial/Revolution — play cards (PRIORITY 50)
    InitialChooseFactionLeaderPendingDecision,
    PlayStatesmenAndConcessionsPendingDecision,
    # Revolution phase (PRIORITY 50)
    FinishCardTradingPendingDecision,
    DecideWhetherToRevoltPendingDecision,
    LayDownCommandPendingDecision,
]
