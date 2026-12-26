from typing import Any, Dict, Optional, List
from rorapp.actions.meta.base import ActionBase, ExecutionResult
from rorapp.classes.random_resolver import RandomResolver
from rorapp.classes.faction_status_item import FactionStatusItem
from rorapp.game_state.game_state_snapshot import GameStateSnapshot
from rorapp.helpers.cold.active_motion import get_defeated_measures
from rorapp.helpers.hot.prosecution_eligible import (
    get_minor_prosecution_reasons,
    has_minor_prosecution_target,
)
from rorapp.actions.helpers.cold.senate_proposal import faction_can_propose
from rorapp.actions.helpers.hot.senate_proposal import senate_open_for_proposals
from rorapp.actions.helpers.hot.senator_options import senator_option
from rorapp.helpers.hot.text import pluralize, possessive
from rorapp.actions.helpers.cold.create_voting_motion import create_voting_motion
from rorapp.models import AvailableAction, Faction, Game, Measure, Motion, Senator, Log


class ProposeMinorProsecutionAction(ActionBase):
    NAME = "Propose minor prosecution"
    POSITION = 0

    @classmethod
    def is_allowed(
        cls, game_state: GameStateSnapshot, faction_id: int
    ) -> Optional[Faction]:

        faction = game_state.get_faction(faction_id)
        if not faction:
            return None

        # Find censor senator
        censor = next(
            (s for s in game_state.senators if s.has_title(Senator.Title.CENSOR)),
            None,
        )
        if not censor:
            return None

        if (
            senate_open_for_proposals(game_state, Game.SubPhase.PROSECUTION)
            and faction_can_propose(game_state, faction, allow_tribune=False)
            and game_state.game.prosecutions_remaining >= 1
            and not any(
                f
                for f in game_state.factions
                if f.has_status_item(FactionStatusItem.CALLED_TO_VOTE)
            )
            and has_minor_prosecution_target(
                game_state.senators,
                game_state.defeated_measures,
                censor.id,
            )
        ):
            return faction
        return None

    @classmethod
    def get_schema(
        cls, snapshot: GameStateSnapshot, faction: Faction
    ) -> List[AvailableAction]:

        censor = next(
            (s for s in snapshot.senators if s.has_title(Senator.Title.CENSOR)),
            None,
        )
        if not censor:
            return []

        defeated_measures = snapshot.defeated_measures

        # Eligible accused: alive, in Rome, not censor, has at least one valid reason
        eligible_accused = []
        for senator in snapshot.senators:
            if (
                senator.alive
                and senator.location == "Rome"
                and senator.id != censor.id
                and get_minor_prosecution_reasons(senator, defeated_measures)
            ):
                eligible_accused.append(senator)

        # Eligible prosecutors: alive, has faction, not accused (handled via conditions), not censor
        eligible_prosecutors = sorted(
            [
                s
                for s in snapshot.senators
                if s.alive and s.faction and s.location == "Rome" and s.id != censor.id
            ],
            key=lambda s: s.family_name,
        )

        eligible_accused = sorted(eligible_accused, key=lambda s: s.family_name)

        # Build reason options per accused (using context)
        accused_options = []
        for senator in eligible_accused:
            available_reasons = get_minor_prosecution_reasons(
                senator, defeated_measures
            )
            accused_options.append(
                senator_option(senator, signals={
                    "accused_id": senator.id,
                }, context={
                    "reasons": available_reasons,
                })
            )

        # Build per-reason mapping of which accused senator IDs have each reason available
        reason_to_senator_ids: dict[str, set[int]] = {}
        for senator in eligible_accused:
            for r in get_minor_prosecution_reasons(senator, defeated_measures):
                reason_to_senator_ids.setdefault(r, set()).add(senator.id)

        all_eligible_ids = {s.id for s in eligible_accused}

        # Each reason gets conditions excluding senators who don't have that reason,
        # so only valid reasons appear when a specific accused is selected
        reason_options = [
            {
                "value": reason,
                "name": (
                    reason[len("corruption via "):]
                    if reason.startswith("corruption via ")
                    else reason
                ),
                "conditions": [
                    {
                        "value1": "signal:accused_id",
                        "operation": "!=",
                        "value2": senator_id,
                    }
                    for senator_id in sorted(
                        all_eligible_ids - reason_to_senator_ids[reason]
                    )
                ],
            }
            for reason in sorted(reason_to_senator_ids.keys())
        ]

        prosecutor_options = [
            senator_option(s, conditions=[
                {
                    "value1": "signal:accused_id",
                    "operation": "!=",
                    "value2": s.id,
                }
            ])
            for s in eligible_prosecutors
        ]

        return [
            AvailableAction(
                game=snapshot.game,
                faction=faction,
                base_name=cls.NAME,
                position=cls.POSITION,
                field_descriptors=[
                    {
                        "type": "select",
                        "name": "Accused",
                        "group_by": "faction",
                        "options": accused_options,
                    },
                    {
                        "type": "select",
                        "name": "Reason",
                        "options": reason_options,
                    },
                    {
                        "type": "select",
                        "name": "Prosecutor",
                        "group_by": "faction",
                        "options": prosecutor_options,
                    },
                ],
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

        game = Game.objects.get(id=game_id)
        senators = Senator.objects.filter(game=game_id)

        accused_id = selection["Accused"]
        reason_str = selection["Reason"]
        prosecutor_id = selection["Prosecutor"]

        if accused_id == prosecutor_id:
            return ExecutionResult(
                False, "The accused cannot serve as their own prosecutor."
            )

        accused = senators.get(id=accused_id)
        prosecutor = senators.get(id=prosecutor_id)

        valid_reasons = get_minor_prosecution_reasons(
            accused, get_defeated_measures(game)
        )
        if reason_str not in valid_reasons:
            return ExecutionResult(False, "Invalid prosecution reason.")

        # Create motion and measure
        faction = Faction.objects.get(game=game_id, id=faction_id)
        params = {
            "accused": accused.id,
            "prosecutor": prosecutor.id,
            "reason": reason_str,
        }
        motion = create_voting_motion(
            game, faction, Measure.Type.MINOR_PROSECUTION, params,
            f"Prosecute {accused.display_name} for {reason_str}",
            named_senators=[accused, prosecutor],
        )

        # Set extra roles on the motion
        motion.add_senator_role(accused.id, Motion.SenatorRole.ACCUSED)
        motion.add_senator_role(prosecutor.id, Motion.SenatorRole.PROSECUTOR)
        motion.vote_modifiers = {"accused_influence_nay": accused.influence}
        motion.save(update_fields=["senator_roles", "vote_modifiers"])

        # Set extra senator status items
        accused.add_status_item(Senator.StatusItem.ACCUSED)
        accused.save()
        prosecutor.add_status_item(Senator.StatusItem.CONSENT_REQUIRED)
        prosecutor.save()

        proposal_description = f"Prosecute {accused.display_name} for {reason_str}"
        censor = next(
            (s for s in senators if s.has_title(Senator.Title.CENSOR)),
            None,
        )
        censor_name = censor.display_name if censor else "Censor"
        Log.create_object(
            game_id,
            f"{censor_name} proposed the motion: {proposal_description}. {prosecutor.display_name} must consent to serve as prosecutor.",
        )
        if accused.influence > 0:
            Log.create_object(
                game_id,
                f"{possessive(accused.display_name)} influence adds {pluralize(accused.influence, 'vote')} against the conviction.",
            )

        return ExecutionResult(True)
