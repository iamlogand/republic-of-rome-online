from typing import List, Tuple

from rorapp.classes.pending_decision_description import PendingDecisionDescription
from rorapp.game_state.game_state_snapshot import GameStateSnapshot
from rorapp.helpers.active_motion import has_active_proposal
from rorapp.models import Game, Senator
from rorapp.pending_decisions.meta.base import PendingDecisionBase


class SenateInstallationPendingDecision(PendingDecisionBase):
    PRIORITY = 5

    @classmethod
    def get_decisions(
        cls, snapshot: GameStateSnapshot
    ) -> List[Tuple[int, str]]:
        game = snapshot.game
        if game.phase != Game.Phase.SENATE:
            return []

        # Consular office assignment — faction has both incoming consuls
        if game.sub_phase == Game.SubPhase.CONSULAR_ELECTION and not has_active_proposal(
            game
        ):
            by_faction: dict[int, list] = {}
            for s in snapshot.senators:
                if (
                    s.has_status_item(Senator.StatusItem.INCOMING_CONSUL)
                    and s.faction_id is not None
                ):
                    by_faction.setdefault(s.faction_id, []).append(s)

            for faction_id, senators in by_faction.items():
                if len(senators) == 2:
                    return [
                        (
                            faction_id,
                            PendingDecisionDescription.ASSIGN_CONSULAR_OFFICES,
                        )
                    ]
                if len(senators) == 1:
                    senator = senators[0]
                    if not senator.has_status_item(
                        Senator.StatusItem.PREFERS_ROME_CONSUL
                    ) and not senator.has_status_item(
                        Senator.StatusItem.PREFERS_FIELD_CONSUL
                    ):
                        return [
                            (
                                faction_id,
                                PendingDecisionDescription.SELECT_CONSULAR_OFFICE,
                            )
                        ]

        # Master of Horse appointment
        if game.sub_phase == Game.SubPhase.MASTER_OF_HORSE_APPOINTMENT:
            for s in snapshot.senators:
                if (
                    s.has_title(Senator.Title.DICTATOR)
                    and s.faction_id is not None
                ):
                    return [
                        (
                            s.faction_id,
                            PendingDecisionDescription.APPOINT_MASTER_OF_HORSE,
                        )
                    ]

        # Dictator appointment
        if game.sub_phase == Game.SubPhase.DICTATOR_APPOINTMENT:
            for s in snapshot.senators:
                if s.faction_id is None:
                    continue
                faction = snapshot.get_faction(s.faction_id)
                if faction is None:
                    continue
                from rorapp.classes.faction_status_item import FactionStatusItem

                if faction.has_status_item(
                    FactionStatusItem.SKIPPED
                ) or faction.has_status_item(FactionStatusItem.DONE):
                    continue
                if s.has_title(Senator.Title.ROME_CONSUL) or s.has_title(
                    Senator.Title.FIELD_CONSUL
                ):
                    return [
                        (
                            s.faction_id,
                            PendingDecisionDescription.APPOINT_DICTATOR,
                        )
                    ]

        return []
