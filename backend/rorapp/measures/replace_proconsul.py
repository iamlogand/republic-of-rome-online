from typing import List, Tuple

from rorapp.game_state.game_state_projection import GameStateProjection
from rorapp.measures.helpers.hot.campaign_options import get_campaign_options_with_availability
from rorapp.helpers.hot.campaign_properties import is_land_victory, is_rebel_army
from rorapp.helpers.cold.minimum_force import get_minimum_force_error
from rorapp.measures.helpers.hot.force_consent import requires_force_consent_projected
from rorapp.measures.helpers.hot.force_options import get_reserve_force_options
from rorapp.helpers.cold.proposal_available import replacing_proconsul_proposal_available
from rorapp.helpers.cold.unit_lists import unit_list_to_string
from rorapp.helpers.hot.senator_options import get_senator_options_with_availability
from rorapp.measures.meta.base import GroupType, MeasureBase, ParameterSchema
import rorapp.measures.meta.measure_available_reasons as R
import rorapp.measures.meta.measure_validate_reasons as V
from rorapp.measures.helpers.hot.commander_eligibility import commander_ineligibility_reasons
from rorapp.measures.helpers.cold.presiding_magistrate_departure import close_senate_for_departure
from rorapp.models import Campaign, Fleet, Game, Legion, Log, Motion, Senator, War


class ReplaceProconsulMeasure(MeasureBase):
    GROUP_TYPE = GroupType.DEPLOYMENT
    ALLOW_MULTIPLE = True

    class PARAMETER_SCHEMA(ParameterSchema):
        campaign: int | None = None
        new_commander: int | None = None
        legion_ids: list[int] | None = None
        fleet_ids: list[int] | None = None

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
            if not is_land_victory(c)
            and not is_rebel_army(c)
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

        field_consul_in_rome = any(
            s
            for s in projection.senators
            if s.faction_id
            and s.alive
            and s.location == "Rome"
            and s.has_title(Senator.Title.FIELD_CONSUL)
        )

        return get_senator_options_with_availability(
            projection.senators,
            lambda s: commander_ineligibility_reasons(
                s, master_of_horse_exists, field_consul_in_rome
            ),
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
            if is_land_victory(c):
                reasons.append(R.CAMPAIGN_LAND_VICTORY)
            if is_rebel_army(c):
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
            **get_reserve_force_options(projection),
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
        for key in ("legion_ids", "fleet_ids"):
            valid_ids = {o["id"] for o in options.get(key, []) if o.get("available", True)}
            if sanitized.get(key):
                sanitized[key] = [uid for uid in sanitized[key] if uid in valid_ids]
        return sanitized

    @classmethod
    def _resulting_force(
        cls, projection: GameStateProjection, parameters: dict
    ) -> Tuple[int, int]:
        """Land and naval force once the new commander's forces join the campaign (1.09.644)."""
        campaign_id = parameters.get("campaign")
        legion_ids = parameters.get("legion_ids") or []
        fleet_ids = parameters.get("fleet_ids") or []
        land_force = sum(
            l.strength
            for l in projection.legions
            if l.campaign_id == campaign_id or l.id in legion_ids
        )
        naval_force = sum(
            1
            for f in projection.fleets
            if f.campaign_id == campaign_id or f.id in fleet_ids
        )
        return land_force, naval_force

    @classmethod
    def validate(cls, projection: GameStateProjection, parameters: dict) -> List[str]:
        errors = []
        options = cls.get_options(projection)

        campaign_id = parameters.get("campaign")
        new_commander_id = parameters.get("new_commander")
        legion_ids = parameters.get("legion_ids") or []
        fleet_ids = parameters.get("fleet_ids") or []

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

        valid_legion_ids = {o["id"] for o in options.get("legion_ids", []) if o.get("available", True)}
        for legion_id in legion_ids:
            if legion_id not in valid_legion_ids:
                errors.append(V.legion_not_available(legion_id, "deployment"))
        valid_fleet_ids = {o["id"] for o in options.get("fleet_ids", []) if o.get("available", True)}
        for fleet_id in fleet_ids:
            if fleet_id not in valid_fleet_ids:
                errors.append(V.fleet_not_available(fleet_id, "deployment"))

        if not errors and campaign_id and new_commander_id:
            campaign = next(
                (c for c in projection.campaigns if c.id == campaign_id), None
            )
            war = next(
                (w for w in projection.wars if w.id == campaign.war_id), None
            ) if campaign else None

            if campaign and war:
                # Check force minimums
                land_force, naval_force = cls._resulting_force(projection, parameters)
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

        old_commander_name = (
            old_commander.display_name if old_commander else "the commander"
        )
        proposal = f"Relieve {old_commander_name} of command in the {war.name}, replacing him"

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

        legions = sorted(
            Legion.objects.filter(id__in=parameters.get("legion_ids") or []),
            key=lambda l: l.number,
        )
        fleets = sorted(
            Fleet.objects.filter(id__in=parameters.get("fleet_ids") or []),
            key=lambda f: f.number,
        )
        if legions or fleets:
            units_text = unit_list_to_string(legions, fleets)
            proposal += f" and sending {units_text.replace(' ', ' additional ', 1)}"

        return proposal

    @classmethod
    def get_named_senator_ids(cls, parameters: dict) -> List[int]:
        ids = []
        if parameters.get("new_commander"):
            ids.append(parameters["new_commander"])
        return ids

    @classmethod
    def get_consent_senator_ids(
        cls, projection: GameStateProjection, parameters: dict
    ) -> List[int]:
        campaign_id = parameters.get("campaign")
        new_commander_id = parameters.get("new_commander")
        if not campaign_id or not new_commander_id:
            return []

        campaign = next((c for c in projection.campaigns if c.id == campaign_id), None)
        if not campaign or not campaign.war_id:
            return []

        new_commander = next((s for s in projection.senators if s.id == new_commander_id), None)
        war = next((w for w in projection.wars if w.id == campaign.war_id), None)
        if not new_commander or not war:
            return []

        land_force, naval_force = cls._resulting_force(projection, parameters)

        master_of_horse = None
        if new_commander.has_title(Senator.Title.DICTATOR):
            master_of_horse = next(
                (s for s in projection.senators if s.has_title(Senator.Title.MASTER_OF_HORSE)),
                None,
            )
        combined_military = new_commander.military + (
            master_of_horse.military if master_of_horse else 0
        )

        if requires_force_consent_projected(
            projection, war, land_force, naval_force, combined_military
        ):
            return [new_commander.id]
        return []

    @classmethod
    def prepare_for_voting(
        cls, game: Game, motion: Motion, parameters: dict
    ) -> None:
        pass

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

        # Additional forces join the campaign with the new commander (1.09.644)
        legion_ids = parameters.get("legion_ids") or []
        fleet_ids = parameters.get("fleet_ids") or []
        legions = [l for l in projection.legions if l.id in legion_ids]
        fleets = [f for f in projection.fleets if f.id in fleet_ids]
        for legion in legions:
            legion.campaign_id = campaign.id
        for fleet in fleets:
            fleet.campaign_id = campaign.id

        log_text = f"{new_commander.display_name}"
        if master_of_horse:
            log_text += f" and {master_of_horse.display_name}"
        old_commander_name = (
            old_commander.display_name if old_commander else "the commander"
        )
        log_text += f" departed Rome, relieving {old_commander_name} in the {war.name}"
        if legions or fleets:
            units_text = unit_list_to_string(
                sorted(legions, key=lambda l: l.number),
                sorted(fleets, key=lambda f: f.number),
            )
            log_text += f" and adding {units_text}"
        log_text += "."
        if old_commander:
            log_text += f" {old_commander.display_name} returned to Rome."
        projection.log_messages.append(log_text)

        # Close senate if presiding magistrate is departing
        close_senate_for_departure(projection, new_commander)
