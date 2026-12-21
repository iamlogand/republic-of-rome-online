from typing import List, Tuple

from rorapp.game_state.game_state_projection import GameStateProjection
from rorapp.helpers.minimum_force import get_minimum_force_error, requires_force_consent
from rorapp.helpers.proposal_available import reinforcing_proconsul_proposal_available
from rorapp.helpers.unit_lists import unit_list_to_string
from rorapp.measures.meta.measure_base import GroupType, MeasureBase, ParameterSchema
from rorapp.models import Campaign, Fleet, Game, Legion, Motion, Senator, War


class ReinforceProconsulMeasure(MeasureBase):
    group_type = GroupType.DEPLOYMENT

    class parameter_schema(ParameterSchema):
        campaign: int | None = None
        legion_ids: list[int] | None = None
        fleet_ids: list[int] | None = None

    @classmethod
    def _reinforceable_campaigns(cls, projection: GameStateProjection) -> list:
        return [
            c
            for c in projection.campaigns
            if not c.land_victory
            and not c.rebel_army
            and c.commander_id is not None
            and not c.recently_deployed
        ]

    @classmethod
    def is_available(cls, projection: GameStateProjection) -> Tuple[bool, List[str]]:
        reasons = []
        if projection.game.sub_phase != Game.SubPhase.OTHER_BUSINESS:
            reasons.append("Only available during other business")
        if not reinforcing_proconsul_proposal_available(projection):
            reasons.append("No campaigns available to reinforce or no reserve forces")
        return len(reasons) == 0, reasons

    @classmethod
    def get_options(cls, projection: GameStateProjection) -> dict:
        campaigns = cls._reinforceable_campaigns(projection)
        available_legions = sorted(
            [l for l in projection.legions if l.campaign_id is None],
            key=lambda l: l.number,
        )
        available_fleets = sorted(
            [f for f in projection.fleets if f.campaign_id is None],
            key=lambda f: f.number,
        )
        return {
            "campaign": [
                {"id": c.id, "object_class": "campaign"} for c in campaigns
            ],
            "legion_ids": [
                {"id": l.id, "object_class": "legion"} for l in available_legions
            ],
            "fleet_ids": [
                {"id": f.id, "object_class": "fleet"} for f in available_fleets
            ],
        }

    @classmethod
    def sanitize(cls, options: dict, parameters: dict) -> dict:
        sanitized = dict(parameters)
        valid_campaign_ids = {o["id"] for o in options.get("campaign", [])}
        valid_legion_ids = {o["id"] for o in options.get("legion_ids", [])}
        valid_fleet_ids = {o["id"] for o in options.get("fleet_ids", [])}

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
            errors.append("Campaign is required")
            return errors

        options = cls.get_options(projection)
        valid_campaign_ids = {o["id"] for o in options.get("campaign", [])}
        if campaign_id not in valid_campaign_ids:
            errors.append("Invalid campaign selected")
            return errors

        valid_legion_ids = {o["id"] for o in options.get("legion_ids", [])}
        valid_fleet_ids = {o["id"] for o in options.get("fleet_ids", [])}

        for lid in legion_ids:
            if lid not in valid_legion_ids:
                errors.append(f"Legion {lid} is not available for reinforcement")
        for fid in fleet_ids:
            if fid not in valid_fleet_ids:
                errors.append(f"Fleet {fid} is not available for reinforcement")

        if not legion_ids and not fleet_ids:
            errors.append("At least one legion or fleet must be selected")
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
        return f"Reinforce {campaign.display_name} with {units_text} in the {war.name}"

    @classmethod
    def get_named_senator_ids(cls, parameters: dict) -> List[int]:
        return []

    @classmethod
    def prepare_for_voting(
        cls, game: Game, motion: Motion, parameters: dict
    ) -> None:
        campaign_id = parameters.get("campaign")
        legion_ids = parameters.get("legion_ids") or []
        fleet_ids = parameters.get("fleet_ids") or []
        if not campaign_id:
            return

        campaign = Campaign.objects.get(game=game, id=campaign_id)
        if not campaign.commander_id or not campaign.war_id:
            return

        commander = Senator.objects.get(game=game, id=campaign.commander_id)
        war = War.objects.get(game=game, id=campaign.war_id)

        # Calculate total forces after reinforcement
        existing_legions = list(Legion.objects.filter(campaign=campaign, destroyed=False))
        existing_fleets = list(Fleet.objects.filter(campaign=campaign, destroyed=False))
        new_legions = list(Legion.objects.filter(game=game, id__in=legion_ids))
        land_force = sum(l.strength for l in existing_legions) + sum(
            l.strength for l in new_legions
        )
        naval_force = len(existing_fleets) + len(fleet_ids)

        if requires_force_consent(
            game.id, war, land_force, naval_force, commander.military
        ):
            commander.add_status_item(Senator.StatusItem.CONSENT_REQUIRED)
            commander.save()

            motion.add_senator_role(commander.id, Motion.SenatorRole.CONSENT_REQUIRED)
            motion.save(update_fields=["senator_roles"])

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
            f"{units_text} {verb} sent to reinforce {campaign.display_name} in the {war_name}."
        )
