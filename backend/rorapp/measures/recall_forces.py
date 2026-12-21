from typing import List, Tuple

from rorapp.game_state.game_state_projection import GameStateProjection
from rorapp.game_state.game_state_snapshot import GameStateSnapshot
from rorapp.game_state.persist_projection import persist_projection
from rorapp.helpers.minimum_force import get_minimum_force_error, requires_force_consent
from rorapp.helpers.proposal_available import recalling_forces_proposal_available
from rorapp.helpers.unit_lists import unit_list_to_string
from rorapp.measures.meta.measure_base import GroupType, MeasureBase, ParameterSchema
from rorapp.models import Campaign, Fleet, Game, Legion, Measure, Motion, Senator, War


class RecallForcesMeasure(MeasureBase):
    group_type = GroupType.DEPLOYMENT

    class parameter_schema(ParameterSchema):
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
            if not c.land_victory
            and not c.rebel_army
            and (c.commander_id is None or c.commander_id in proconsul_ids)
            and not c.recently_deployed
            and not c.recently_reinforced
        ]

    @classmethod
    def is_available(cls, projection: GameStateProjection) -> Tuple[bool, List[str]]:
        reasons = []
        if projection.game.sub_phase != Game.SubPhase.OTHER_BUSINESS:
            reasons.append("Only available during other business")
        if not recalling_forces_proposal_available(projection):
            reasons.append("No forces available to recall")
        return len(reasons) == 0, reasons

    @classmethod
    def get_options(cls, projection: GameStateProjection) -> dict:
        campaigns = cls._recallable_campaigns(projection)
        campaign_options = [
            {"id": c.id, "object_class": "campaign"} for c in campaigns
        ]

        # All legions and fleets in recallable campaigns
        campaign_ids = {c.id for c in campaigns}
        recallable_legions = sorted(
            [l for l in projection.legions if l.campaign_id in campaign_ids],
            key=lambda l: l.number,
        )
        recallable_fleets = sorted(
            [f for f in projection.fleets if f.campaign_id in campaign_ids],
            key=lambda f: f.number,
        )

        return {
            "campaign": campaign_options,
            "legion_ids": [
                {"id": l.id, "object_class": "legion", "campaign_id": l.campaign_id}
                for l in recallable_legions
            ],
            "fleet_ids": [
                {"id": f.id, "object_class": "fleet", "campaign_id": f.campaign_id}
                for f in recallable_fleets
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
            errors.append("Campaign is required")
            return errors

        campaign = next(
            (c for c in projection.campaigns if c.id == campaign_id), None
        )
        if not campaign:
            errors.append("Invalid campaign selected")
            return errors

        # All units must belong to the selected campaign
        campaign_legions = [l for l in projection.legions if l.campaign_id == campaign_id]
        campaign_fleets = [f for f in projection.fleets if f.campaign_id == campaign_id]
        campaign_legion_ids = {l.id for l in campaign_legions}
        campaign_fleet_ids = {f.id for f in campaign_fleets}

        for lid in legion_ids:
            if lid not in campaign_legion_ids:
                errors.append(f"Legion {lid} is not in the selected campaign")
        for fid in fleet_ids:
            if fid not in campaign_fleet_ids:
                errors.append(f"Fleet {fid} is not in the selected campaign")

        if not recall_commander and not legion_ids and not fleet_ids:
            errors.append("At least some forces or the commander must be recalled")
            return errors

        # If recalling commander, must recall ALL forces
        if recall_commander:
            if set(lid for lid in legion_ids) != campaign_legion_ids:
                errors.append("All legions must be recalled when recalling the commander")
            if set(fid for fid in fleet_ids) != campaign_fleet_ids:
                errors.append("All fleets must be recalled when recalling the commander")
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
        proposal += f" {campaign.display_name} in the {war.name}"
        return proposal

    @classmethod
    def get_named_senator_ids(cls, parameters: dict) -> List[int]:
        return []

    @classmethod
    def prepare_for_voting(
        cls, game: Game, motion: Motion, parameters: dict
    ) -> None:
        campaign_id = parameters.get("campaign")
        recall_commander = parameters.get("recall_commander") or False
        legion_ids = parameters.get("legion_ids") or []
        fleet_ids = parameters.get("fleet_ids") or []

        if recall_commander or not campaign_id:
            return

        campaign = Campaign.objects.get(game=game, id=campaign_id)
        if not campaign.commander_id or not campaign.war_id:
            return

        commander = Senator.objects.get(game=game, id=campaign.commander_id)
        war = War.objects.get(game=game, id=campaign.war_id)

        # Calculate remaining forces
        campaign_legions = list(Legion.objects.filter(campaign=campaign))
        campaign_fleets = list(Fleet.objects.filter(campaign=campaign))
        remaining_legions = [l for l in campaign_legions if l.id not in set(legion_ids)]
        remaining_fleets = [f for f in campaign_fleets if f.id not in set(fleet_ids)]
        land_force = sum(l.strength for l in remaining_legions)
        naval_force = len(remaining_fleets)

        if requires_force_consent(
            game.id, war, land_force, naval_force, commander.military
        ):
            commander.add_status_item(Senator.StatusItem.CONSENT_REQUIRED)
            commander.save()

            motion.add_senator_role(commander.id, Motion.SenatorRole.CONSENT_REQUIRED)
            motion.save(update_fields=["senator_roles"])

    @classmethod
    def execute(
        cls, game_id: int, parameters: dict, measure: "Measure | None" = None
    ) -> None:
        """Delete the campaign from DB when recalling all forces, since
        persist_projection cannot delete objects."""
        campaign_id = parameters.get("campaign")
        recall_commander = parameters.get("recall_commander") or False
        legion_ids = set(parameters.get("legion_ids") or [])
        fleet_ids = set(parameters.get("fleet_ids") or [])

        snapshot = GameStateSnapshot(game_id)
        projection = GameStateProjection(snapshot)
        cls.project(projection, parameters)
        persist_projection(projection)

        # persist_projection only saves; it can't delete. Handle deletion here.
        if campaign_id:
            remaining_legions = Legion.objects.filter(campaign_id=campaign_id).exists()
            remaining_fleets = Fleet.objects.filter(campaign_id=campaign_id).exists()
            if not remaining_legions and not remaining_fleets:
                Campaign.objects.filter(id=campaign_id).delete()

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
