from typing import Any, Dict, List, Optional
from rorapp.actions.meta.base import ActionBase, ExecutionResult
from rorapp.classes.faction_status_item import FactionStatusItem
from rorapp.classes.random_resolver import RandomResolver
from rorapp.game_state.game_state_snapshot import GameStateSnapshot
from rorapp.helpers.cold.active_motion import (
    compute_motion_description as compute_motion_description_cold,
    get_voting_motion as get_voting_motion_cold,
    has_active_proposal as has_active_proposal_cold,
)
from rorapp.helpers.hot.active_motion import (
    compute_motion_description,
    get_voting_motion,
    has_active_proposal,
    motion_has_measure_type,
)
from rorapp.helpers.cold.clear_proposal_state import clear_proposal_state
from rorapp.helpers.cold.end_prosecutions import end_prosecutions
from rorapp.actions.helpers.cold.tribune import faction_has_tribune, spend_tribune
from rorapp.models import AvailableAction, Faction, Game, Log, Measure, Motion, Senator


class VetoWithTribuneAction(ActionBase):
    NAME = "Veto with tribune"
    POSITION = 100

    @classmethod
    def is_allowed(
        cls, game_state: GameStateSnapshot, faction_id: int
    ) -> Optional[Faction]:

        faction = game_state.get_faction(faction_id)
        if not (
            faction
            and game_state.game.phase == Game.Phase.SENATE
            and game_state.game.sub_phase != Game.SubPhase.ASSASSINATION_RESOLUTION
            # A special major prosecution cannot be vetoed (1.09.74)
            and game_state.game.sub_phase
            != Game.SubPhase.SPECIAL_MAJOR_PROSECUTION
            and has_active_proposal(game_state.motions)
            and not any(
                s
                for s in game_state.senators
                if s.has_status_item(Senator.StatusItem.CONSENT_REQUIRED)
            )
            and faction_has_tribune(faction, game_state.senators)
            and not faction.has_status_item(FactionStatusItem.DONE)
        ):
            return None

        # A Consul for Life nomination cannot be vetoed (1.09.152). An Intrigue
        # card may still cancel a tribune-raised one, but those are not implemented.
        motion = get_voting_motion(game_state.motions)
        if motion and motion_has_measure_type(motion, Measure.Type.NOMINATE_CONSUL_FOR_LIFE):
            return None

        # Proposals raised by the Dictator (as PM) cannot be vetoed.
        # This does NOT apply when: the Dictator stepped down (no PM title) or the
        # proposal was raised via tribune by another faction.
        dictator_is_pm = any(
            s
            for s in game_state.senators
            if s.has_title(Senator.Title.DICTATOR)
            and s.has_title(Senator.Title.PRESIDING_MAGISTRATE)
        )
        if dictator_is_pm:
            tribune_proposal = any(
                f.has_status_item(FactionStatusItem.PROPOSED_VIA_TRIBUNE)
                for f in game_state.factions
            )
            if not tribune_proposal:
                return None

        return faction

    @classmethod
    def get_schema(
        cls, snapshot: GameStateSnapshot, faction: Faction
    ) -> List[AvailableAction]:
        return [
            AvailableAction(
                game=snapshot.game,
                faction=faction,
                base_name=cls.NAME,
                position=cls.POSITION,
                field_descriptors=[],
            )
        ]

    @classmethod
    def execute(
        cls,
        game_id: int,
        faction_id: int,
        snapshot: GameStateSnapshot,
        selection: Dict[str, Any],
        random_resolver: RandomResolver,
    ) -> ExecutionResult:

        faction = Faction.objects.get(game=game_id, id=faction_id)
        game = Game.objects.get(id=game_id)

        senators = list(Senator.objects.filter(game=game_id, faction=faction_id))
        if not faction_has_tribune(faction, senators):
            return ExecutionResult(False, "No tribune available.")
        if not has_active_proposal_cold(game):
            return ExecutionResult(False, "No proposal on the floor.")

        motion = get_voting_motion_cold(game)

        if motion and motion.measures.filter(type=Measure.Type.NOMINATE_CONSUL_FOR_LIFE).exists():
            return ExecutionResult(
                False, "A Consul for Life nomination cannot be vetoed."
            )

        is_prosecution = motion is not None and motion.measures.filter(
            type__in=[Measure.Type.MAJOR_PROSECUTION, Measure.Type.MINOR_PROSECUTION, Measure.Type.SPECIAL_MAJOR_PROSECUTION]
        ).exists()

        spend_tribune(game_id, faction_id)

        vetoed_proposal = compute_motion_description_cold(motion) if motion else ""

        if is_prosecution:
            is_major = motion is not None and motion.measures.filter(type=Measure.Type.MAJOR_PROSECUTION).exists()
            if is_major:
                game.prosecutions_remaining = 0
            else:
                game.prosecutions_remaining = max(0, game.prosecutions_remaining - 1)

        game.save()

        if motion:
            motion.status = Motion.Status.VETOED
            motion.save(update_fields=["status"])

        clear_proposal_state(game_id)

        Log.create_object(
            game_id,
            f"{faction.display_name} played a tribune to veto the motion: {vetoed_proposal}.",
        )

        # If all prosecutions used up, close the prosecution phase
        if is_prosecution:
            game.refresh_from_db()
            if game.prosecutions_remaining == 0:
                end_prosecutions(game_id)

        return ExecutionResult(True)
