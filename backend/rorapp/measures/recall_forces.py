from typing import List, Tuple

from rorapp.game_state.game_state_projection import GameStateProjection
from rorapp.measures.helpers.hot.campaign_options import get_campaign_options_with_availability
from rorapp.helpers.hot.campaign_properties import get_campaign_display_name, is_land_victory, is_rebel_army
from rorapp.measures.helpers.hot.force_options import get_force_options_with_availability
from rorapp.helpers.cold.minimum_force import get_minimum_force_error
from rorapp.measures.helpers.hot.force_consent import requires_force_consent_projected
from rorapp.helpers.cold.proposal_available import recalling_forces_proposal_available
from rorapp.helpers.cold.unit_lists import unit_list_to_string
from rorapp.measures.meta.base import GroupType, MeasureBase, ParameterSchema
import rorapp.measures.meta.measure_available_reasons as R
import rorapp.measures.meta.measure_validate_reasons as V
from rorapp.models import Campaign, Fleet, Game, Legion, Motion, Senator, War


class RecallForcesMeasure(MeasureBase):
    GROUP_TYPE = GroupType.DEPLOYMENT
    ALLOW_MULTIPLE = True

    class PARAMETER_SCHEMA(ParameterSchema):
        campaign: int | None = None
        recall_commander: bool | None = None
        legion_ids: list[int] | None = None
        fleet_ids: list[int] | None = None

    @classmethod
    def _recallable_campaigns(cls, projection: GameStateProjection) -> list:
        proconsul_ids = [
            s.id
            for s in projection.senators
            if s.has_title(Senator.Title.PROCONSUL)
        ]
        return [
            c
            for c in projection.campaigns
            if not is_land_victory(c)
            and not is_rebel_army(c)
            and (c.commander_id is None or c.commander_id in proconsul_ids)
            and not c.recently_deployed
            and not c.recently_reinforced
        ]

    @classmethod
    def is_available(cls, projection: GameStateProjection) -> Tuple[bool, List[str]]:
        reasons = []
        if projection.game.sub_phase != Game.SubPhase.OTHER_BUSINESS:
            reasons.append(R.ONLY_OTHER_BUSINESS)
        if not recalling_forces_proposal_available(projection):
            reasons.append(R.NO_FORCES_TO_RECALL)
        return len(reasons) == 0, reasons

    @classmethod
    def _campaign_ineligibility_reasons(cls, campaign) -> list[str]:
        """Return reasons a campaign's forces can't be recalled."""
        reasons = []
        if is_land_victory(campaign):
            reasons.append(R.CAMPAIGN_LAND_VICTORY)
        if is_rebel_army(campaign):
            reasons.append(R.PART_OF_REBEL_ARMY)
        if campaign.recently_deployed:
            reasons.append(R.RECENTLY_DEPLOYED_THIS_TURN)
        if campaign.recently_reinforced:
            reasons.append(R.RECENTLY_REINFORCED_THIS_TURN)
        return reasons

    @classmethod
    def _campaign_ineligibility(cls, projection: GameStateProjection):
        proconsul_ids = [
            s.id
            for s in projection.senators
            if s.has_title(Senator.Title.PROCONSUL)
        ]

        def ineligibility(c):
            reasons = cls._campaign_ineligibility_reasons(c)
            if (
                not reasons
                and c.commander_id is not None
                and c.commander_id not in proconsul_ids
            ):
                reasons.append(R.COMMANDER_NOT_PROCONSUL)
            return reasons

        return ineligibility

    @classmethod
    def get_options(cls, projection: GameStateProjection) -> dict:
        ineligibility = cls._campaign_ineligibility(projection)
        campaign_options = get_campaign_options_with_availability(
            projection.campaigns, ineligibility
        )

        # Build a map of campaign_id -> ineligibility reasons for force options
        campaign_reasons = {}
        for o in campaign_options:
            if not o["available"]:
                campaign_reasons[o["id"]] = o["reasons"]

        # All deployed (non-destroyed) forces
        all_deployed_legions = sorted(
            [l for l in projection.legions if l.campaign_id is not None and not l.destroyed],
            key=lambda l: l.number,
        )
        all_deployed_fleets = sorted(
            [f for f in projection.fleets if f.campaign_id is not None and not f.destroyed],
            key=lambda f: f.number,
        )

        def force_ineligibility(f):
            return campaign_reasons.get(f.campaign_id, [])

        legion_options = get_force_options_with_availability(
            all_deployed_legions,
            force_ineligibility,
            extra_fields=lambda f: {"campaign_id": f.campaign_id},
        )
        fleet_options = get_force_options_with_availability(
            all_deployed_fleets,
            force_ineligibility,
            extra_fields=lambda f: {"campaign_id": f.campaign_id},
        )

        return {
            "campaign": campaign_options,
            "legion_ids": legion_options,
            "fleet_ids": fleet_options,
        }

    @classmethod
    def sanitize(cls, options: dict, parameters: dict) -> dict:
        sanitized = dict(parameters)
        valid_campaign_ids = {o["id"] for o in options.get("campaign", []) if o.get("available", True)}
        valid_legion_ids = {o["id"] for o in options.get("legion_ids", []) if o.get("available", True)}
        valid_fleet_ids = {o["id"] for o in options.get("fleet_ids", []) if o.get("available", True)}

        if sanitized.get("campaign") not in valid_campaign_ids:
            sanitized["campaign"] = None
            sanitized["recall_commander"] = None
        if sanitized.get("legion_ids"):
            sanitized["legion_ids"] = [
                lid for lid in sanitized["legion_ids"] if lid in valid_legion_ids
            ]
        if sanitized.get("fleet_ids"):
            sanitized["fleet_ids"] = [
                fid for fid in sanitized["fleet_ids"] if fid in valid_fleet_ids
            ]
        return sanitized

    @classmethod
    def validate(cls, projection: GameStateProjection, parameters: dict) -> List[str]:
        errors = []

        campaign_id = parameters.get("campaign")
        recall_commander = parameters.get("recall_commander") or False
        legion_ids = parameters.get("legion_ids") or []
        fleet_ids = parameters.get("fleet_ids") or []

        if campaign_id is None:
            errors.append(V.CAMPAIGN_REQUIRED)
            return errors

        campaign = next(
            (c for c in projection.campaigns if c.id == campaign_id), None
        )
        if not campaign:
            errors.append(V.INVALID_CAMPAIGN)
            return errors

        # All units must belong to the selected campaign
        campaign_legions = [l for l in projection.legions if l.campaign_id == campaign_id]
        campaign_fleets = [f for f in projection.fleets if f.campaign_id == campaign_id]
        campaign_legion_ids = {l.id for l in campaign_legions}
        campaign_fleet_ids = {f.id for f in campaign_fleets}

        for lid in legion_ids:
            if lid not in campaign_legion_ids:
                errors.append(V.legion_not_in_campaign(lid))
        for fid in fleet_ids:
            if fid not in campaign_fleet_ids:
                errors.append(V.fleet_not_in_campaign(fid))

        if not recall_commander and not legion_ids and not fleet_ids:
            errors.append(V.AT_LEAST_SOME_FORCES_OR_COMMANDER)
            return errors

        # If recalling commander, must recall ALL forces
        if recall_commander:
            if set(lid for lid in legion_ids) != campaign_legion_ids:
                errors.append(V.ALL_LEGIONS_MUST_BE_RECALLED)
            if set(fid for fid in fleet_ids) != campaign_fleet_ids:
                errors.append(V.ALL_FLEETS_MUST_BE_RECALLED)
        else:
            # Check remaining forces meet war minimums
            if not errors and campaign.war_id:
                war = next(
                    (w for w in projection.wars if w.id == campaign.war_id), None
                )
                if war:
                    remaining_legions = [
                        l for l in campaign_legions if l.id not in set(legion_ids)
                    ]
                    remaining_fleets = [
                        f for f in campaign_fleets if f.id not in set(fleet_ids)
                    ]
                    land_force = sum(l.strength for l in remaining_legions)
                    naval_force = len(remaining_fleets)
                    force_error = get_minimum_force_error(war, land_force, naval_force)
                    if force_error:
                        errors.append(force_error)

        return errors

    @classmethod
    def get_description(cls, game_id: int, parameters: dict) -> str:
        campaign_id = parameters.get("campaign")
        recall_commander = parameters.get("recall_commander") or False
        legion_ids = parameters.get("legion_ids") or []
        fleet_ids = parameters.get("fleet_ids") or []

        campaign = Campaign.objects.get(game_id=game_id, id=parameters["campaign"])
        war = War.objects.get(game_id=game_id, id=campaign.war_id)
        legions = sorted(
            Legion.objects.filter(id__in=legion_ids), key=lambda l: l.number
        )
        fleets = sorted(
            Fleet.objects.filter(id__in=fleet_ids), key=lambda f: f.number
        )

        commander = None
        if recall_commander and campaign.commander_id:
            commander = Senator.objects.get(game_id=game_id, id=campaign.commander_id)

        proposal = "Recall"
        if commander:
            proposal += f" {commander.display_name}"
            if legions and fleets:
                proposal += ","
            elif legions or fleets:
                proposal += " and"
        if legions or fleets:
            proposal += f" {unit_list_to_string(list(legions), list(fleets))}"
        proposal += " from"
        if not campaign.commander:
            proposal += " the"
        proposal += f" {get_campaign_display_name(campaign)} in the {war.name}"
        return proposal

    @classmethod
    def get_named_senator_ids(cls, parameters: dict) -> List[int]:
        return []

    @classmethod
    def get_consent_senator_ids(
        cls, projection: GameStateProjection, parameters: dict, motion_owner_id: int
    ) -> List[int]:
        campaign_id = parameters.get("campaign")
        recall_commander = parameters.get("recall_commander") or False
        legion_ids = set(parameters.get("legion_ids") or [])
        fleet_ids = set(parameters.get("fleet_ids") or [])

        if recall_commander or not campaign_id:
            return []

        campaign = next((c for c in projection.campaigns if c.id == campaign_id), None)
        if not campaign or not campaign.commander_id or not campaign.war_id:
            return []

        commander = next((s for s in projection.senators if s.id == campaign.commander_id), None)
        war = next((w for w in projection.wars if w.id == campaign.war_id), None)
        if not commander or not war:
            return []

        # Calculate remaining forces
        campaign_legions = [l for l in projection.legions if l.campaign_id == campaign_id and not l.destroyed]
        campaign_fleets = [f for f in projection.fleets if f.campaign_id == campaign_id and not f.destroyed]
        remaining_legions = [l for l in campaign_legions if l.id not in legion_ids]
        remaining_fleets = [f for f in campaign_fleets if f.id not in fleet_ids]
        land_force = sum(l.strength for l in remaining_legions)
        naval_force = len(remaining_fleets)

        if requires_force_consent_projected(
            projection, war, land_force, naval_force, commander.military
        ):
            return [commander.id]
        return []

    @classmethod
    def prepare_for_voting(
        cls, game: Game, motion: Motion, parameters: dict
    ) -> None:
        pass

    @classmethod
    def project(cls, projection: GameStateProjection, parameters: dict) -> None:
        campaign_id = parameters.get("campaign")
        recall_commander = parameters.get("recall_commander") or False
        legion_ids = set(parameters.get("legion_ids") or [])
        fleet_ids = set(parameters.get("fleet_ids") or [])

        campaign = next(
            (c for c in projection.campaigns if c.id == campaign_id), None
        )
        if not campaign:
            return

        if campaign.recently_deployed or campaign.recently_reinforced:
            return

        # Recall units
        recalled_legions = [l for l in projection.legions if l.id in legion_ids]
        recalled_fleets = [f for f in projection.fleets if f.id in fleet_ids]
        for legion in recalled_legions:
            legion.campaign_id = None
        for fleet in recalled_fleets:
            fleet.campaign_id = None

        # Recall commander
        commander = None
        if recall_commander and campaign.commander_id:
            commander = next(
                (s for s in projection.senators if s.id == campaign.commander_id),
                None,
            )
            if commander:
                commander.location = "Rome"
                commander.remove_title(Senator.Title.PROCONSUL)
                campaign.commander_id = None

        # Remove empty campaign
        remaining_legions = [
            l for l in projection.legions if l.campaign_id == campaign_id
        ]
        remaining_fleets = [
            f for f in projection.fleets if f.campaign_id == campaign_id
        ]
        if not remaining_legions and not remaining_fleets and campaign.commander_id is None:
            projection.campaigns = [
                c for c in projection.campaigns if c.id != campaign_id
            ]

        # Log
        log_parts = []
        if commander:
            log_parts.append(f"{commander.display_name} returned to Rome.")
        if recalled_legions or recalled_fleets:
            units_text = unit_list_to_string(
                sorted(recalled_legions, key=lambda l: l.number),
                sorted(recalled_fleets, key=lambda f: f.number),
            )
            log_parts.append(f"{units_text} returned to the reserve forces.")
        if log_parts:
            projection.log_messages.append(" ".join(log_parts))
