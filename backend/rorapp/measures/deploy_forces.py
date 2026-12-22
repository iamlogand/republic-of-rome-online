from typing import List

from rorapp.game_state.game_state_projection import GameStateProjection
from rorapp.helpers.force_options import (
    get_force_options_with_availability,
    get_war_name_for_campaign,
)
from rorapp.helpers.minimum_force import get_minimum_force_error, requires_force_consent
from rorapp.helpers.senator_options import get_senator_options_with_availability
from rorapp.measures.meta.projection_helpers import close_senate_for_departure
from rorapp.helpers.text import format_list
from rorapp.helpers.unit_lists import unit_list_to_string
from rorapp.measures.meta.measure_base import GroupType, MeasureBase, ParameterSchema
import rorapp.measures.meta.measure_available_reasons as R
import rorapp.measures.meta.measure_validate_reasons as V
from rorapp.models import Campaign, Fleet, Game, Legion, Log, Motion, Senator, War


class DeployForcesMeasure(MeasureBase):
    group_type = GroupType.DEPLOYMENT
    allow_multiple = True

    class parameter_schema(ParameterSchema):
        commander: int | None = None
        master_of_horse: int | None = None
        legion_ids: list[int] | None = None
        fleet_ids: list[int] | None = None
        war: int | None = None

    @classmethod
    def is_available(cls, projection):
        options = cls.get_options(projection)
        reasons = []
        if projection.game.sub_phase != Game.SubPhase.OTHER_BUSINESS:
            reasons.append(R.ONLY_OTHER_BUSINESS)
        if not any(o.get("available", True) for o in options["commander"]):
            reasons.append(R.NO_AVAILABLE_COMMANDERS)
        if not options["war"]:
            reasons.append(R.NO_ACTIVE_WARS)
        available_forces = any(
            o.get("available", True)
            for o in options["legion_ids"] + options["fleet_ids"]
        )
        if not available_forces:
            reasons.append(R.NO_AVAILABLE_FORCES)
        return len(reasons) == 0, reasons

    @classmethod
    def get_options(cls, projection: GameStateProjection) -> dict:
        master_of_horse_exists = any(
            s for s in projection.senators if s.has_title(Senator.Title.MASTER_OF_HORSE)
        )

        # Rome Consul can only be deployed if Field Consul has already been deployed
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

        def commander_ineligibility(s):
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

        commander_options = get_senator_options_with_availability(
            projection.senators, commander_ineligibility
        )

        # Force availability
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

        legion_options = get_force_options_with_availability(
            all_legions, force_ineligibility
        )
        fleet_options = get_force_options_with_availability(
            all_fleets, force_ineligibility
        )

        target_wars = sorted(projection.wars, key=lambda w: w.id)

        return {
            "commander": commander_options,
            "legion_ids": legion_options,
            "fleet_ids": fleet_options,
            "war": [{"id": w.id} for w in target_wars],
        }

    @classmethod
    def sanitize(cls, options: dict, parameters: dict) -> dict:
        sanitized = dict(parameters)
        valid_commander_ids = {o["id"] for o in options["commander"] if o.get("available", True)}
        valid_war_ids = {o["id"] for o in options["war"]}
        valid_legion_ids = {o["id"] for o in options["legion_ids"] if o.get("available", True)}
        valid_fleet_ids = {o["id"] for o in options["fleet_ids"] if o.get("available", True)}

        if sanitized.get("commander") not in valid_commander_ids:
            sanitized["commander"] = None
        if sanitized.get("war") not in valid_war_ids:
            sanitized["war"] = None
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
        options = cls.get_options(projection)

        commander_id = parameters.get("commander")
        if commander_id is None:
            errors.append(V.COMMANDER_REQUIRED)
        elif commander_id not in [o["id"] for o in options["commander"] if o.get("available", True)]:
            errors.append(V.INVALID_COMMANDER)

        war_id = parameters.get("war")
        if war_id is None:
            errors.append(V.TARGET_WAR_REQUIRED)
        elif war_id not in [o["id"] for o in options["war"]]:
            errors.append(V.INVALID_WAR)

        legion_ids = parameters.get("legion_ids") or []
        valid_legion_ids = {o["id"] for o in options["legion_ids"] if o.get("available", True)}
        for legion_id in legion_ids:
            if legion_id not in valid_legion_ids:
                errors.append(V.legion_not_available(legion_id, "deployment"))

        fleet_ids = parameters.get("fleet_ids") or []
        valid_fleet_ids = {o["id"] for o in options["fleet_ids"] if o.get("available", True)}
        for fleet_id in fleet_ids:
            if fleet_id not in valid_fleet_ids:
                errors.append(V.fleet_not_available(fleet_id, "deployment"))

        if not legion_ids and not fleet_ids:
            errors.append(V.AT_LEAST_ONE_FORCE_REQUIRED)

        # Validate minimum force for the war type
        if not errors and war_id:
            war = next((w for w in projection.wars if w.id == war_id), None)
            if war:
                selected_legions = [
                    l for l in projection.legions if l.id in legion_ids
                ]
                land_force = sum(l.strength for l in selected_legions)
                naval_force = len(fleet_ids)

                existing_campaign = next(
                    (
                        c
                        for c in projection.campaigns
                        if c.war_id == war_id and c.commander_id is None
                    ),
                    None,
                )
                if existing_campaign:
                    land_force += sum(
                        l.strength
                        for l in projection.legions
                        if l.campaign_id == existing_campaign.id
                    )
                    naval_force += sum(
                        1
                        for f in projection.fleets
                        if f.campaign_id == existing_campaign.id
                    )

                force_error = get_minimum_force_error(war, land_force, naval_force)
                if force_error:
                    errors.append(force_error)

        return errors

    @classmethod
    def get_description(cls, game_id: int, parameters: dict) -> str:
        commander = Senator.objects.get(game_id=game_id, id=parameters["commander"])
        war = War.objects.get(game_id=game_id, id=parameters["war"])

        proposal = f"Deploy {commander.display_name}"
        is_dictator = commander.has_title(Senator.Title.DICTATOR)
        if is_dictator:
            master_of_horse = Senator.objects.filter(
                game_id=game_id,
                alive=True,
                faction__isnull=False,
                titles__contains=[Senator.Title.MASTER_OF_HORSE.value],
            ).first()
            if master_of_horse:
                proposal += f" and {master_of_horse.display_name}"

        legion_ids = parameters.get("legion_ids") or []
        fleet_ids = parameters.get("fleet_ids") or []
        legions = sorted(
            Legion.objects.filter(id__in=legion_ids), key=lambda l: l.number
        )
        fleets = sorted(Fleet.objects.filter(id__in=fleet_ids), key=lambda f: f.number)
        if legions or fleets:
            proposal += " with command of"
        proposal += f" {unit_list_to_string(list(legions), list(fleets))}"
        proposal += f" to the {war.name}"
        return proposal

    @classmethod
    def get_named_senator_ids(cls, parameters: dict) -> List[int]:
        ids = []
        if parameters.get("commander"):
            ids.append(parameters["commander"])
        return ids

    @classmethod
    def prepare_for_voting(
        cls, game: Game, motion: Motion, parameters: dict
    ) -> None:
        commander_id = parameters.get("commander")
        war_id = parameters.get("war")
        legion_ids = parameters.get("legion_ids") or []
        fleet_ids = parameters.get("fleet_ids") or []

        senators = list(Senator.objects.filter(game=game, alive=True))
        commander = next((s for s in senators if s.id == commander_id), None)
        if not commander or war_id is None:
            return

        war = War.objects.get(game=game, id=war_id)
        is_dictator = commander.has_title(Senator.Title.DICTATOR)

        # Mark Master of Horse as named in proposal
        if is_dictator:
            master_of_horse = next(
                (
                    s
                    for s in senators
                    if s.has_title(Senator.Title.MASTER_OF_HORSE)
                ),
                None,
            )
            if master_of_horse:
                master_of_horse.add_status_item(
                    Senator.StatusItem.NAMED_IN_PROPOSAL
                )
                master_of_horse.save()
        else:
            master_of_horse = None

        # Compute total force including existing campaign units
        legions = list(Legion.objects.filter(game=game, id__in=legion_ids))
        fleets = list(Fleet.objects.filter(game=game, id__in=fleet_ids))
        land_force = sum(l.strength for l in legions)
        naval_force = len(fleets)

        existing_campaign = Campaign.objects.filter(
            war=war, dissolved=False, commander__isnull=True
        ).first()
        if existing_campaign:
            land_force += sum(
                l.strength for l in existing_campaign.legions.filter(destroyed=False)
            )
            naval_force += existing_campaign.fleets.filter(destroyed=False).count()

        # Check if force consent is required
        combined_military = commander.military + (
            master_of_horse.military if master_of_horse else 0
        )
        if requires_force_consent(
            game.id, war, land_force, naval_force, combined_military
        ):
            commander.add_status_item(Senator.StatusItem.CONSENT_REQUIRED)
            commander.save()

            motion.add_senator_role(
                commander.id, Motion.SenatorRole.CONSENT_REQUIRED
            )
            motion.save(update_fields=["senator_roles"])

            last_log = Log.objects.filter(game=game).order_by("-id").first()
            if last_log:
                last_log.text += (
                    f" {commander.display_name} must consent to"
                    f" the risky command."
                )
                last_log.save()

    @classmethod
    def project(cls, state: GameStateProjection, parameters: dict) -> None:
        commander_id = parameters.get("commander")
        war_id = parameters.get("war")
        legion_ids = parameters.get("legion_ids") or []
        fleet_ids = parameters.get("fleet_ids") or []

        commander = next((s for s in state.senators if s.id == commander_id), None)
        war = next((w for w in state.wars if w.id == war_id), None)
        if not commander or not war:
            return

        is_dictator = commander.has_title(Senator.Title.DICTATOR)
        master_of_horse = (
            next(
                (
                    s
                    for s in state.senators
                    if s.has_title(Senator.Title.MASTER_OF_HORSE)
                ),
                None,
            )
            if is_dictator
            else None
        )

        # Create or join campaign
        existing_campaign = next(
            (
                c
                for c in state.campaigns
                if c.war_id == war_id and c.commander_id is None
            ),
            None,
        )
        if existing_campaign:
            existing_campaign.commander_id = commander.id
            existing_campaign.recently_deployed = True
            campaign = existing_campaign
        else:
            campaign = Campaign(
                id=state.next_id(),
                game_id=state.game.id,
                war_id=war.id,
                commander_id=commander.id,
            )
            state.campaigns.append(campaign)

        # Assign legions and fleets to the campaign
        for legion in state.legions:
            if legion.id in legion_ids:
                legion.campaign_id = campaign.id
        for fleet in state.fleets:
            if fleet.id in fleet_ids:
                fleet.campaign_id = campaign.id

        # Master of Horse accompanies the Dictator
        if master_of_horse:
            campaign.master_of_horse_id = master_of_horse.id
            master_of_horse.location = war.location

        # Commander departs Rome
        commander.location = war.location
        departure_text = f"{commander.display_name} departed Rome to the {war.name} in {war.location}."
        if master_of_horse:
            departure_text = f"{commander.display_name} and {master_of_horse.display_name} departed Rome to the {war.name} in {war.location}."
        state.log_messages.append(departure_text)

        # Activate the war if not already active
        if war.status != War.Status.ACTIVE:
            original_status = war.status
            war.status = War.Status.ACTIVE

            message = f"Rome's actions have escalated the {war.name} from {original_status} to active."

            if original_status == War.Status.IMMINENT:
                inactive_leaders = [
                    el
                    for el in state.enemy_leaders
                    if not el.active
                    and (
                        el.war_name == war.name
                        or (
                            el.series_name == war.series_name
                            and el.war_name is None
                            and war.series_name is not None
                        )
                    )
                ]
                if inactive_leaders:
                    for leader in inactive_leaders:
                        leader.active = True
                    leaders_text = format_list([l.name for l in inactive_leaders])
                    message += f" The war is joined by {leaders_text}."

            state.log_messages.append(message)

        # Close senate if the presiding magistrate is departing
        close_senate_for_departure(state, commander)
