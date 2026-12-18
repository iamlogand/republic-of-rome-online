from typing import List

from rorapp.game_state.game_state_projection import GameStateProjection
from rorapp.helpers.hrao import highest_ranking_senator
from rorapp.helpers.minimum_force import get_minimum_force_error, requires_force_consent
from rorapp.helpers.text import format_list
from rorapp.helpers.unit_lists import unit_list_to_string
from rorapp.measures.meta.measure_base import GroupType, MeasureBase, ParameterSchema
from rorapp.models import Campaign, Fleet, Game, Legion, Log, Motion, Senator, War


class DeployForcesMeasure(MeasureBase):
    group_type = GroupType.DEPLOYMENT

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
        if not options["commander"]:
            reasons.append("No available commanders")
        if not options["war"]:
            reasons.append("No active wars")
        if not options["legion_ids"] and not options["fleet_ids"]:
            reasons.append("No available forces")
        return len(reasons) == 0, reasons

    @classmethod
    def get_options(cls, projection: GameStateProjection) -> dict:
        master_of_horse_exists = any(
            s for s in projection.senators if s.has_title(Senator.Title.MASTER_OF_HORSE)
        )

        available_commanders = sorted(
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
            s for s in available_commanders if s.has_title(Senator.Title.FIELD_CONSUL)
        ]
        field_consul = field_consuls[0] if len(field_consuls) == 1 else None
        if field_consul and field_consul.location == "Rome":
            available_commanders = [
                s
                for s in available_commanders
                if not s.has_title(Senator.Title.ROME_CONSUL)
            ]

        available_legions = sorted(
            [l for l in projection.legions if l.campaign_id is None],
            key=lambda l: l.number,
        )
        available_fleets = sorted(
            [f for f in projection.fleets if f.campaign_id is None],
            key=lambda f: f.number,
        )

        target_wars = sorted(projection.wars, key=lambda w: w.id)

        return {
            "commander": [
                {"id": s.id, "object_class": "senator"} for s in available_commanders
            ],
            "legion_ids": [
                {"id": l.id, "object_class": "legion"} for l in available_legions
            ],
            "fleet_ids": [
                {"id": f.id, "object_class": "fleet"} for f in available_fleets
            ],
            "war": [{"id": w.id, "object_class": "war"} for w in target_wars],
        }

    @classmethod
    def sanitize(cls, options: dict, parameters: dict) -> dict:
        sanitized = dict(parameters)
        valid_commander_ids = {o["id"] for o in options["commander"]}
        valid_war_ids = {o["id"] for o in options["war"]}
        valid_legion_ids = {o["id"] for o in options["legion_ids"]}
        valid_fleet_ids = {o["id"] for o in options["fleet_ids"]}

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
            errors.append("Commander is required")
        elif commander_id not in [o["id"] for o in options["commander"]]:
            errors.append("Invalid commander selected")

        war_id = parameters.get("war")
        if war_id is None:
            errors.append("Target war is required")
        elif war_id not in [o["id"] for o in options["war"]]:
            errors.append("Invalid war selected")

        legion_ids = parameters.get("legion_ids") or []
        valid_legion_ids = {o["id"] for o in options["legion_ids"]}
        for legion_id in legion_ids:
            if legion_id not in valid_legion_ids:
                errors.append(f"Legion {legion_id} is not available for deployment")

        fleet_ids = parameters.get("fleet_ids") or []
        valid_fleet_ids = {o["id"] for o in options["fleet_ids"]}
        for fleet_id in fleet_ids:
            if fleet_id not in valid_fleet_ids:
                errors.append(f"Fleet {fleet_id} is not available for deployment")

        if not legion_ids and not fleet_ids:
            errors.append("At least one legion or fleet must be selected")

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
                titles__contains=[Senator.Title.MASTER_OF_HORSE],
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
        if not commander:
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
            war=war, commander__isnull=True
        ).first()
        if existing_campaign:
            land_force += sum(
                l.strength for l in existing_campaign.legions.all()
            )
            naval_force += existing_campaign.fleets.count()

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
        if commander.has_title(Senator.Title.PRESIDING_MAGISTRATE):
            for senator in state.senators:
                if senator.has_title(Senator.Title.PRESIDING_MAGISTRATE):
                    senator.remove_title(Senator.Title.PRESIDING_MAGISTRATE)

            state.log_messages.append(
                f"Following the departure of {commander.display_name}, "
                f"the presiding magistrate, the Senate meeting has closed."
            )

            if commander.has_title(Senator.Title.HRAO):
                eligible = [
                    s
                    for s in state.senators
                    if s.faction_id and s.alive and s.location == "Rome"
                ]
                new_hrao = highest_ranking_senator(eligible)
                if new_hrao:
                    for s in state.senators:
                        if s.has_title(Senator.Title.HRAO) and s.id != new_hrao.id:
                            s.remove_title(Senator.Title.HRAO)
                    new_hrao.add_title(Senator.Title.HRAO)
                    faction = next(
                        (f for f in state.factions if f.id == new_hrao.faction_id),
                        None,
                    )
                    if faction:
                        state.log_messages.append(
                            f"{new_hrao.display_name} of {faction.display_name} became HRAO"
                        )

            state.game.sub_phase = state.game.SubPhase.END
