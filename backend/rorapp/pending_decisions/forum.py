from typing import List, Tuple

from rorapp.classes.faction_status_item import FactionStatusItem
from rorapp.classes.pending_decision_description import PendingDecisionDescription
from rorapp.game_state.game_state_snapshot import GameStateSnapshot
from rorapp.models import Game, Senator
from rorapp.pending_decisions.meta.base import PendingDecisionBase


class ForumPendingDecision(PendingDecisionBase):
    PRIORITY = 50

    @classmethod
    def get_decisions(
        cls, snapshot: GameStateSnapshot
    ) -> List[Tuple[int, str]]:
        game = snapshot.game
        if game.phase != Game.Phase.FORUM:
            return []

        sub_phase = game.sub_phase

        # Faction leader — faction with current initiative
        if sub_phase == Game.SubPhase.FACTION_LEADER:
            for faction in snapshot.factions:
                if faction.has_status_item(FactionStatusItem.CURRENT_INITIATIVE):
                    return [
                        (
                            faction.id,
                            PendingDecisionDescription.CHOOSE_FACTION_LEADER,
                        )
                    ]

        # Persuasion attempt — faction with current initiative
        if sub_phase == Game.SubPhase.PERSUASION_ATTEMPT:
            for faction in snapshot.factions:
                if faction.has_status_item(FactionStatusItem.CURRENT_INITIATIVE):
                    return [
                        (faction.id, PendingDecisionDescription.ATTEMPT_PERSUASION)
                    ]

        # Persuasion decision — faction with a senator who is the persuader
        if sub_phase == Game.SubPhase.PERSUASION_DECISION:
            for faction in snapshot.factions:
                if any(
                    s.has_status_item(Senator.StatusItem.PERSUADER)
                    for s in snapshot.senators
                    if s.faction and s.faction.id == faction.id
                ):
                    return [
                        (
                            faction.id,
                            PendingDecisionDescription.CONTINUE_PERSUASION,
                        )
                    ]

        # Counter-bribe — faction that is the current counter-briber
        if sub_phase == Game.SubPhase.PERSUASION_COUNTER_BRIBE:
            for faction in snapshot.factions:
                if faction.has_status_item(
                    FactionStatusItem.CURRENT_COUNTER_BRIBER
                ):
                    return [
                        (faction.id, PendingDecisionDescription.COUNTER_BRIBE)
                    ]

        # Attract knight — faction with current initiative
        if sub_phase == Game.SubPhase.ATTRACT_KNIGHT:
            for faction in snapshot.factions:
                if faction.has_status_item(FactionStatusItem.CURRENT_INITIATIVE):
                    return [
                        (faction.id, PendingDecisionDescription.ATTRACT_KNIGHT)
                    ]

        # Sponsor games — faction with current initiative
        if sub_phase == Game.SubPhase.SPONSOR_GAMES:
            for faction in snapshot.factions:
                if faction.has_status_item(FactionStatusItem.CURRENT_INITIATIVE):
                    return [
                        (faction.id, PendingDecisionDescription.SPONSOR_GAMES)
                    ]

        # Initiative auction — current bidder or auction winner
        if sub_phase == Game.SubPhase.INITIATIVE_AUCTION:
            for faction in snapshot.factions:
                if faction.has_status_item(FactionStatusItem.CURRENT_BIDDER):
                    return [
                        (
                            faction.id,
                            PendingDecisionDescription.BID_FOR_INITIATIVE,
                        )
                    ]
            for faction in snapshot.factions:
                if faction.has_status_item(FactionStatusItem.AUCTION_WINNER):
                    return [
                        (
                            faction.id,
                            PendingDecisionDescription.PAY_FOR_INITIATIVE,
                        )
                    ]

        # Storm at sea — faction with AWAITING_DECISION
        if sub_phase == Game.SubPhase.STORM_AT_SEA:
            for faction in snapshot.factions:
                if faction.has_status_item(FactionStatusItem.AWAITING_DECISION):
                    return [
                        (
                            faction.id,
                            PendingDecisionDescription.RESOLVE_STORM_AT_SEA,
                        )
                    ]

        # Enemy leader dies — faction controlling the HRAO
        if sub_phase == Game.SubPhase.ENEMY_LEADER_DIES:
            hrao = next(
                (
                    s
                    for s in snapshot.senators
                    if s.has_title(Senator.Title.HRAO)
                ),
                None,
            )
            if hrao and hrao.faction_id is not None:
                return [
                    (
                        hrao.faction_id,
                        PendingDecisionDescription.SELECT_ENEMY_LEADER_TO_DIE,
                    )
                ]

        return []
