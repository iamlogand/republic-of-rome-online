from typing import List, Tuple

from rorapp.game_state.game_state_projection import GameStateProjection
from rorapp.helpers.minimum_force import get_minimum_force_error, requires_force_consent
from rorapp.helpers.proposal_available import replacing_proconsul_proposal_available
from rorapp.measures.meta.measure_base import GroupType, MeasureBase, ParameterSchema
from rorapp.measures.meta.projection_helpers import close_senate_for_departure
from rorapp.models import Campaign, Game, Legion, Log, Motion, Senator, War


class ReplaceProconsulMeasure(MeasureBase):
    group_type = GroupType.DEPLOYMENT

    class parameter_schema(ParameterSchema):
        campaign: int | None = None
        new_commander: int | None = None
        master_of_horse: int | None = None

    @classmethod
    def _replaceable_campaigns(cls, projection: GameStateProjection) -> list:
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
            and c.commander_id is not None
            and c.commander_id in proconsul_ids
            and not c.recently_deployed
            and not c.recently_reinforced
        ]

    @classmethod
    def _eligible_commanders(cls, projection: GameStateProjection) -> list:
        master_of_horse_exists = any(
            s
            for s in projection.senators
            if s.has_title(Senator.Title.MASTER_OF_HORSE)
        )
        commanders = sorted(
            [
                s
                for s in projection.senators
                if s.faction_id
                and s.alive
                and s.location == "Rome"
                and (
                    s.has_title(Senator.Title.ROME_CONSUL)
                    or s.has_title(Senator.Title.FIELD_CONSUL)
                    or (s.has_title(Senator.Title.DICTATOR) and master_of_horse_exists)
                )
            ],
            key=lambda s: s.family_name,
        )

        # Rome Consul can only be deployed if Field Consul has already been deployed
        field_consuls = [
            s for s in commanders if s.has_title(Senator.Title.FIELD_CONSUL)
        ]
        field_consul = field_consuls[0] if len(field_consuls) == 1 else None
        if field_consul and field_consul.location == "Rome":
            commanders = [
                s
                for s in commanders
                if not s.has_title(Senator.Title.ROME_CONSUL)
            ]

        return commanders

    @classmethod
    def is_available(cls, projection: GameStateProjection) -> Tuple[bool, List[str]]:
        reasons = []
        if projection.game.sub_phase != Game.SubPhase.OTHER_BUSINESS:
            reasons.append("Only available during other business")
        if not replacing_proconsul_proposal_available(projection):
            reasons.append("No campaigns available for proconsul replacement")
        return len(reasons) == 0, reasons

    @classmethod
    def get_options(cls, projection: GameStateProjection) -> dict:
        campaigns = cls._replaceable_campaigns(projection)
        commanders = cls._eligible_commanders(projection)
        return {
            "campaign": [
                {"id": c.id, "object_class": "campaign"} for c in campaigns
            ],
            "new_commander": [
                {"id": s.id, "object_class": "senator"} for s in commanders
            ],
        }

    @classmethod
    def sanitize(cls, options: dict, parameters: dict) -> dict:
        sanitized = dict(parameters)
        valid_campaign_ids = {o["id"] for o in options.get("campaign", [])}
        valid_commander_ids = {o["id"] for o in options.get("new_commander", [])}

        if sanitized.get("campaign") not in valid_campaign_ids:
            sanitized["campaign"] = None
        if sanitized.get("new_commander") not in valid_commander_ids:
            sanitized["new_commander"] = None
            sanitized["master_of_horse"] = None
        return sanitized

    @classmethod
    def validate(cls, projection: GameStateProjection, parameters: dict) -> List[str]:
        errors = []
        options = cls.get_options(projection)

        campaign_id = parameters.get("campaign")
        new_commander_id = parameters.get("new_commander")

        valid_campaign_ids = {o["id"] for o in options.get("campaign", [])}
        valid_commander_ids = {o["id"] for o in options.get("new_commander", [])}

        if campaign_id is None:
            errors.append("Campaign is required")
        elif campaign_id not in valid_campaign_ids:
            errors.append("Invalid campaign selected")

        if new_commander_id is None:
            errors.append("Replacement commander is required")
        elif new_commander_id not in valid_commander_ids:
            errors.append("Invalid replacement commander selected")

        if not errors and campaign_id and new_commander_id:
            campaign = next(
                (c for c in projection.campaigns if c.id == campaign_id), None
            )
            war = next(
                (w for w in projection.wars if w.id == campaign.war_id), None
            ) if campaign else None

            if campaign and war:
                # Check force minimums
                campaign_legions = [
                    l for l in projection.legions if l.campaign_id == campaign_id
                ]
                campaign_fleets = [
                    f for f in projection.fleets if f.campaign_id == campaign_id
                ]
                land_force = sum(l.strength for l in campaign_legions)
                naval_force = len(campaign_fleets)
                force_error = get_minimum_force_error(war, land_force, naval_force)
                if force_error:
                    errors.append(force_error)

        return errors

    @classmethod
    def get_description(cls, game_id: int, parameters: dict) -> str:
        campaign = Campaign.objects.get(game_id=game_id, id=parameters["campaign"])
        war = War.objects.get(game_id=game_id, id=campaign.war_id)
        new_commander = Senator.objects.get(game_id=game_id, id=parameters["new_commander"])

        old_commander = None
        if campaign.commander_id:
            old_commander = Senator.objects.get(
                game_id=game_id, id=campaign.commander_id
            )

        proposal = f"Replace {old_commander.display_name if old_commander else 'commander'}"

        is_dictator = new_commander.has_title(Senator.Title.DICTATOR)
        if is_dictator:
            master_of_horse = Senator.objects.filter(
                game_id=game_id,
                alive=True,
                titles__contains=[Senator.Title.MASTER_OF_HORSE.value],
            ).first()
            if master_of_horse:
                proposal += f" with {new_commander.display_name} and {master_of_horse.display_name}"
            else:
                proposal += f" with {new_commander.display_name}"
        else:
            proposal += f" with {new_commander.display_name}"

        proposal += f" in the {war.name}"
        return proposal

    @classmethod
    def get_named_senator_ids(cls, parameters: dict) -> List[int]:
        ids = []
        if parameters.get("new_commander"):
            ids.append(parameters["new_commander"])
        return ids

    @classmethod
    def prepare_for_voting(
        cls, game: Game, motion: Motion, parameters: dict
    ) -> None:
        campaign_id = parameters.get("campaign")
        new_commander_id = parameters.get("new_commander")
        if not campaign_id or not new_commander_id:
            return

        campaign = Campaign.objects.get(game=game, id=campaign_id)
        if not campaign.war_id:
            return

        new_commander = Senator.objects.get(game=game, id=new_commander_id)
        war = War.objects.get(game=game, id=campaign.war_id)

        # Calculate forces
        campaign_legions = list(Legion.objects.filter(campaign=campaign, destroyed=False))
        land_force = sum(l.strength for l in campaign_legions)
        naval_force = campaign.fleets.filter(destroyed=False).count()

        master_of_horse = None
        if new_commander.has_title(Senator.Title.DICTATOR):
            master_of_horse = Senator.objects.filter(
                game=game,
                alive=True,
                titles__contains=[Senator.Title.MASTER_OF_HORSE.value],
            ).first()
        combined_military = new_commander.military + (
            master_of_horse.military if master_of_horse else 0
        )

        if requires_force_consent(
            game.id, war, land_force, naval_force, combined_military
        ):
            new_commander.add_status_item(Senator.StatusItem.CONSENT_REQUIRED)
            new_commander.save()

            motion.add_senator_role(
                new_commander.id, Motion.SenatorRole.CONSENT_REQUIRED
            )
            motion.save(update_fields=["senator_roles"])

            last_log = Log.objects.filter(game=game).order_by("-id").first()
            if last_log:
                last_log.text += (
                    f" {new_commander.display_name} must consent to the risky command."
                )
                last_log.save()

    @classmethod
    def project(cls, projection: GameStateProjection, parameters: dict) -> None:
        campaign_id = parameters.get("campaign")
        new_commander_id = parameters.get("new_commander")

        campaign = next(
            (c for c in projection.campaigns if c.id == campaign_id), None
        )
        if not campaign:
            return

        if campaign.recently_deployed or campaign.recently_reinforced:
            return

        new_commander = next(
            (s for s in projection.senators if s.id == new_commander_id), None
        )
        if not new_commander:
            return

        war = next(
            (w for w in projection.wars if w.id == campaign.war_id), None
        )
        if not war:
            return

        # Return old commander to Rome
        old_commander = next(
            (s for s in projection.senators if s.id == campaign.commander_id),
            None,
        )
        if old_commander:
            old_commander.location = "Rome"
            old_commander.remove_title(Senator.Title.PROCONSUL)

        # Deploy new commander
        campaign.commander_id = new_commander.id
        campaign.recently_deployed = True
        new_commander.location = war.location

        is_dictator = new_commander.has_title(Senator.Title.DICTATOR)
        master_of_horse = None
        if is_dictator:
            master_of_horse = next(
                (
                    s
                    for s in projection.senators
                    if s.has_title(Senator.Title.MASTER_OF_HORSE)
                ),
                None,
            )
            if master_of_horse:
                campaign.master_of_horse_id = master_of_horse.id
                master_of_horse.location = war.location

        log_text = f"{new_commander.display_name}"
        if master_of_horse:
            log_text += f" and {master_of_horse.display_name}"
        log_text += f" departed Rome to take command of {campaign.display_name} in the {war.name}."
        if old_commander:
            log_text += f" {old_commander.display_name} returned to Rome."
        projection.log_messages.append(log_text)

        # Close senate if presiding magistrate is departing
        close_senate_for_departure(projection, new_commander)
