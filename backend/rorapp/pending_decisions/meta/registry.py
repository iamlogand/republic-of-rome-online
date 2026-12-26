from typing import List, Type

from rorapp.pending_decisions import *
from rorapp.pending_decisions.meta.base import PendingDecisionBase

pending_decision_registry: List[Type[PendingDecisionBase]] = [
    # Senate — ordered by priority (lower = wins conflicts)
    SenateConsentPendingDecision,
    SenateUnanimousDefeatPendingDecision,
    SenateInstallationPendingDecision,
    SenateProposalPendingDecision,
    SenateVotingPendingDecision,
    SenateClosePendingDecision,
    SenateSpecialPendingDecision,
    # Non-senate phases
    ForumPendingDecision,
    PopulationPendingDecision,
    CombatPendingDecision,
    RevenuePendingDecision,
    PlayCardsPendingDecision,
    RevolutionPendingDecision,
]
