from typing import List, Tuple

from rorapp.game_state.game_state_projection import GameStateProjection
from rorapp.measures.helpers.hot.campaign_options import get_campaign_options_with_availability
from rorapp.helpers.hot.campaign_properties import get_campaign_display_name, is_land_victory, is_rebel_army
from rorapp.measures.helpers.hot.force_options import (
    get_force_options_with_availability,
    get_war_name_for_campaign,
)
from rorapp.helpers.cold.minimum_force import get_minimum_force_error
from rorapp.measures.helpers.hot.force_consent import requires_force_consent_projected
from rorapp.helpers.cold.proposal_available import reinforcing_proconsul_proposal_available
from rorapp.helpers.cold.unit_lists import unit_list_to_string
from rorapp.measures.meta.base import GroupType, MeasureBase, ParameterSchema
import rorapp.measures.meta.measure_available_reasons as R
import rorapp.measures.meta.measure_validate_reasons as V
from rorapp.models import Campaign, Fleet, Game, Legion, Motion, Senator, War


class ReinforceProconsulMeasure(MeasureBase):
    GROUP_TYPE = GroupType.DEPLOYMENT
    ALLOW_MULTIPLE = True

    class PARAMETER_SCHEMA(ParameterSchema):
        campaign: int | None = None
        legion_ids: list[int] | None = None
        fleet_ids: list[int] | None = None

    @classmethod
    def _reinforceable_campaigns(cls, projection: GameStateProjection) -> list:
        return [
            c
            for c in projection.campaigns
            if not is_land_victory(c)
            and not is_rebel_army(c)
            and c.commander_id is not None
            and not c.recently_deployed
        ]

    @classmethod
    def is_available(cls, projection: GameStateProjection) -> Tuple[bool, List[str]]:
        reasons = []
        if projection.game.sub_phase != Game.SubPhase.OTHER_BUSINESS:
            reasons.append(R.ONLY_OTHER_BUSINESS)
        if not reinforcing_proconsul_proposal_available(projection):
            reasons.append(R.NO_CAMPAIGNS_TO_REINFORCE)
        return len(reasons) == 0, reasons

    @classmethod
    def get_options(cls, projection: GameStateProjection) -> dict:
        def campaign_ineligibility(c):
            reasons = []
            if is_land_victory(c):
                reasons.append(R.CAMPAIGN_LAND_VICTORY)
            if is_rebel_army(c):
                reasons.append(R.PART_OF_REBEL_ARMY)
            if c.commander_id is None:
                reasons.append(R.CAMPAIGN_NO_COMMANDER)
            if c.recently_deployed:
                reasons.append(R.RECENTLY_DEPLOYED_THIS_TURN)
            return reasons

        campaign_options = get_campaign_options_with_availability(
            projection.campaigns, campaign_ineligibility
        )

        all_legions = sorted(
            [l for l in projection.legions if not l.destroyed],
            key=lambda l: l.number,
        )
        all_fleets = sorted(
            [f for f in projection.fleets if not f.destroyed],
            key=lambda f: f.number,
        )

        def force_ineligibility(f):
            if f.campaign_id is not None:
                war_name = get_war_name_for_campaign(f.campaign_id, projection)
                return [R.deployed_to(war_name)]
            return []

        return {
            "campaign": campaign_options,
            "legion_ids": get_force_options_with_availability(all_legions, force_ineligibility),
            "fleet_ids": get_force_options_with_availability(all_fleets, force_ineligibility),
        }

    @classmethod
    def sanitize(cls, options: dict, parameters: dict) -> dict:
        sanitized = dict(parameters)
        valid_campaign_ids = {o["id"] for o in options.get("campaign", []) if o.get("available", True)}
        valid_legion_ids = {o["id"] for o in options.get("legion_ids", []) if o.get("available", True)}
        valid_fleet_ids = {o["id"] for o in options.get("fleet_ids", []) if o.get("available", True)}

        if sanitized.get("campaign") not in valid_campaign_ids:
            sanitized["campaign"] = None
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
        legion_ids = parameters.get("legion_ids") or []
        fleet_ids = parameters.get("fleet_ids") or []

        if campaign_id is None:
            errors.append(V.CAMPAIGN_REQUIRED)
            return errors

        options = cls.get_options(projection)
        valid_campaign_ids = {o["id"] for o in options.get("campaign", []) if o.get("available", True)}
        if campaign_id not in valid_campaign_ids:
            errors.append(V.INVALID_CAMPAIGN)
            return errors

        valid_legion_ids = {o["id"] for o in options.get("legion_ids", []) if o.get("available", True)}
        valid_fleet_ids = {o["id"] for o in options.get("fleet_ids", []) if o.get("available", True)}

        for lid in legion_ids:
            if lid not in valid_legion_ids:
                errors.append(V.legion_not_available_for_reinforcement(lid))
        for fid in fleet_ids:
            if fid not in valid_fleet_ids:
                errors.append(V.fleet_not_available_for_reinforcement(fid))

        if not legion_ids and not fleet_ids:
            errors.append(V.AT_LEAST_ONE_FORCE_REQUIRED)
            return errors

        # Check war-specific force requirements
        campaign = next(
            (c for c in projection.campaigns if c.id == campaign_id), None
        )
        if campaign and campaign.war_id:
            war = next(
                (w for w in projection.wars if w.id == campaign.war_id), None
            )
            if war:
                existing_legions = [
                    l for l in projection.legions if l.campaign_id == campaign_id
                ]
                existing_fleets = [
                    f for f in projection.fleets if f.campaign_id == campaign_id
                ]
                new_legions = [
                    l for l in projection.legions if l.id in set(legion_ids)
                ]
                land_force = sum(l.strength for l in existing_legions) + sum(
                    l.strength for l in new_legions
                )
                naval_force = len(existing_fleets) + len(fleet_ids)
                force_error = get_minimum_force_error(war, land_force, naval_force)
                if force_error:
                    errors.append(force_error)

        return errors

    @classmethod
    def get_description(cls, game_id: int, parameters: dict) -> str:
        campaign_id = parameters.get("campaign")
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
        units_text = unit_list_to_string(list(legions), list(fleets))
        return f"Reinforce {get_campaign_display_name(campaign)} with {units_text} in the {war.name}"

    @classmethod
    def get_named_senator_ids(cls, parameters: dict) -> List[int]:
        return []

    @classmethod
    def get_consent_senator_ids(
        cls, projection: GameStateProjection, parameters: dict, motion_owner_id: int
    ) -> List[int]:
        campaign_id = parameters.get("campaign")
        legion_ids = set(parameters.get("legion_ids") or [])
        fleet_ids = set(parameters.get("fleet_ids") or [])
        if not campaign_id:
            return []

        campaign = next((c for c in projection.campaigns if c.id == campaign_id), None)
        if not campaign or not campaign.commander_id or not campaign.war_id:
            return []

        commander = next((s for s in projection.senators if s.id == campaign.commander_id), None)
        war = next((w for w in projection.wars if w.id == campaign.war_id), None)
        if not commander or not war:
            return []

        # Calculate total forces after reinforcement
        existing_legions = [l for l in projection.legions if l.campaign_id == campaign_id and not l.destroyed]
        existing_fleets = [f for f in projection.fleets if f.campaign_id == campaign_id and not f.destroyed]
        new_legions = [l for l in projection.legions if l.id in legion_ids]
        land_force = sum(l.strength for l in existing_legions) + sum(
            l.strength for l in new_legions
        )
        naval_force = len(existing_fleets) + len(fleet_ids)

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
        legion_ids = set(parameters.get("legion_ids") or [])
        fleet_ids = set(parameters.get("fleet_ids") or [])

        campaign = next(
            (c for c in projection.campaigns if c.id == campaign_id), None
        )
        if not campaign:
            return

        if campaign.commander_id is None or campaign.recently_deployed:
            return

        reinforced_legions = []
        reinforced_fleets = []
        for legion in projection.legions:
            if legion.id in legion_ids:
                legion.campaign_id = campaign.id
                reinforced_legions.append(legion)
        for fleet in projection.fleets:
            if fleet.id in fleet_ids:
                fleet.campaign_id = campaign.id
                reinforced_fleets.append(fleet)

        campaign.recently_reinforced = True

        war = next(
            (w for w in projection.wars if w.id == campaign.war_id), None
        )
        war_name = war.name if war else "unknown war"

        units_text = unit_list_to_string(
            sorted(reinforced_legions, key=lambda l: l.number),
            sorted(reinforced_fleets, key=lambda f: f.number),
        )
        verb = "were" if len(reinforced_legions) + len(reinforced_fleets) > 1 else "was"
        projection.log_messages.append(
            f"{units_text} {verb} sent to reinforce {get_campaign_display_name(campaign)} in the {war_name}."
        )
