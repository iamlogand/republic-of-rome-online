from typing import List, Tuple

from rorapp.game_state.game_state_projection import GameStateProjection
from rorapp.helpers.campaign_options import get_campaign_options_with_availability
from rorapp.helpers.minimum_force import get_minimum_force_error, requires_force_consent
from rorapp.helpers.proposal_available import replacing_proconsul_proposal_available
from rorapp.helpers.senator_options import get_senator_options_with_availability
from rorapp.measures.meta.measure_base import GroupType, MeasureBase, ParameterSchema
import rorapp.measures.meta.measure_available_reasons as R
import rorapp.measures.meta.measure_validate_reasons as V
from rorapp.measures.meta.projection_helpers import close_senate_for_departure
from rorapp.models import Campaign, Game, Legion, Log, Motion, Senator, War


class ReplaceProconsulMeasure(MeasureBase):
    group_type = GroupType.DEPLOYMENT
    allow_multiple = True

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
    def _commander_options(cls, projection: GameStateProjection) -> list:
        master_of_horse_exists = any(
            s
            for s in projection.senators
            if s.has_title(Senator.Title.MASTER_OF_HORSE)
        )

        field_consul = next(
            (
                s
                for s in projection.senators
                if s.faction_id
                and s.alive
                and s.location == "Rome"
                and s.has_title(Senator.Title.FIELD_CONSUL)
            ),
            None,
        )
        field_consul_blocks_rome_consul = (
            field_consul is not None and field_consul.location == "Rome"
        )

        def ineligibility(s):
            reasons = []
            if s.location != "Rome":
                reasons.append(R.NOT_IN_ROME)
            is_consul_or_dictator = (
                s.has_title(Senator.Title.ROME_CONSUL)
                or s.has_title(Senator.Title.FIELD_CONSUL)
                or s.has_title(Senator.Title.DICTATOR)
            )
            if not is_consul_or_dictator:
                reasons.append(R.NOT_CONSUL_OR_DICTATOR)
            if s.has_title(Senator.Title.DICTATOR) and not master_of_horse_exists:
                reasons.append(R.NO_MASTER_OF_HORSE)
            if s.has_title(Senator.Title.ROME_CONSUL) and field_consul_blocks_rome_consul:
                reasons.append(R.FIELD_CONSUL_MUST_DEPLOY_FIRST)
            return reasons

        return get_senator_options_with_availability(
            projection.senators, ineligibility
        )

    @classmethod
    def is_available(cls, projection: GameStateProjection) -> Tuple[bool, List[str]]:
        reasons = []
        if projection.game.sub_phase != Game.SubPhase.OTHER_BUSINESS:
            reasons.append(R.ONLY_OTHER_BUSINESS)
        if not replacing_proconsul_proposal_available(projection):
            reasons.append(R.NO_CAMPAIGNS_FOR_REPLACEMENT)
        return len(reasons) == 0, reasons

    @classmethod
    def get_options(cls, projection: GameStateProjection) -> dict:
        proconsul_ids = [
            s.id
            for s in projection.senators
            if s.has_title(Senator.Title.PROCONSUL)
        ]

        def campaign_ineligibility(c):
            reasons = []
            if c.land_victory:
                reasons.append(R.CAMPAIGN_LAND_VICTORY)
            if c.rebel_army:
                reasons.append(R.PART_OF_REBEL_ARMY)
            if c.commander_id is None:
                reasons.append(R.CAMPAIGN_NO_COMMANDER)
            elif c.commander_id not in proconsul_ids:
                reasons.append(R.COMMANDER_NOT_PROCONSUL)
            if c.recently_deployed:
                reasons.append(R.RECENTLY_DEPLOYED_THIS_TURN)
            if c.recently_reinforced:
                reasons.append(R.RECENTLY_REINFORCED_THIS_TURN)
            return reasons

        campaign_options = get_campaign_options_with_availability(
            projection.campaigns, campaign_ineligibility
        )

        return {
            "campaign": campaign_options,
            "new_commander": cls._commander_options(projection),
        }

    @classmethod
    def sanitize(cls, options: dict, parameters: dict) -> dict:
        sanitized = dict(parameters)
        valid_campaign_ids = {o["id"] for o in options.get("campaign", []) if o.get("available", True)}
        valid_commander_ids = {o["id"] for o in options.get("new_commander", []) if o.get("available", True)}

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

        valid_campaign_ids = {o["id"] for o in options.get("campaign", []) if o.get("available", True)}
        valid_commander_ids = {o["id"] for o in options.get("new_commander", []) if o.get("available", True)}

        if campaign_id is None:
            errors.append(V.CAMPAIGN_REQUIRED)
        elif campaign_id not in valid_campaign_ids:
            errors.append(V.INVALID_CAMPAIGN)

        if new_commander_id is None:
            errors.append(V.REPLACEMENT_COMMANDER_REQUIRED)
        elif new_commander_id not in valid_commander_ids:
            errors.append(V.INVALID_REPLACEMENT_COMMANDER)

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
