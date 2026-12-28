import json
from asgiref.sync import sync_to_async
from channels.generic.websocket import AsyncJsonWebsocketConsumer
from channels.db import database_sync_to_async
from django.db import transaction
from rest_framework import serializers

from rorapp.engine import recompute_state, run_measure_pipeline
from rorapp.helpers.hot.timestamps import websocket_timestamp
from rorapp.delivery.get_game_state import get_public_game_state
from rorapp.delivery.send_game_state import send_game_state
from rorapp.models import Game, CombatCalculation, Faction, Measure, Motion, War, Senator
from rorapp.serializers import CombatCalculationSerializer, MeasureSerializer


class GameConsumer(AsyncJsonWebsocketConsumer):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.pending_updates = []
        self.broadcast_task = None

    async def connect(self):
        user = self.scope["user"]

        if user.is_authenticated:
            self.game_id = self.scope["url_route"]["kwargs"]["game_id"]
            self.group_name = f"game_{self.game_id}"

            try:
                await sync_to_async(Game.objects.get)(id=int(self.game_id))
                public_game_state, _ = await sync_to_async(get_public_game_state)(
                    self.game_id
                )
                calculations = await self.get_current_calculations()
                motion_measures = await self.get_active_motion_measures()
            except Exception:
                await self.close()
                return

            await self.accept()

            timestamp = websocket_timestamp()
            await self.send(
                text_data=json.dumps(
                    {
                        "public_game_state": public_game_state,
                        "combat_calculations": calculations,
                        "motion_measures": motion_measures,
                        "timestamp": timestamp,
                    }
                )
            )
            await self.channel_layer.group_add(self.group_name, self.channel_name)

        else:
            await self.close()

    async def disconnect(self, _):
        await self.channel_layer.group_discard(self.group_name, self.channel_name)

    async def receive_json(self, data):
        if "combat_calculations" in data:
            await self.handle_combat_calculations(data)
        elif "motion_measures" in data:
            await self.handle_motion_measures(data)

    async def handle_combat_calculations(self, data):
        user = self.scope["user"]
        is_player = await database_sync_to_async(
            Faction.objects.filter(game=self.game_id, player=user).exists
        )()
        if not is_player:
            return

        incoming_data = data.get("combat_calculations", [])
        timestamp = data.get("timestamp", "")
        calculations = await self.update_calculations(incoming_data)
        await self.channel_layer.group_send(
            self.group_name,
            {
                "type": "broadcast_combat_calculations",
                "data": {
                    "combat_calculations": calculations,
                    "timestamp": timestamp,
                },
            },
        )

    async def broadcast_combat_calculations(self, event):
        await self.send(text_data=json.dumps(event["data"]))

    async def handle_motion_measures(self, data):
        user = self.scope["user"]
        is_player = await database_sync_to_async(
            Faction.objects.filter(game=self.game_id, player=user).exists
        )()
        if not is_player:
            return

        payload = data.get("motion_measures", {})
        timestamp = data.get("timestamp", "")
        result = await self.update_motion_measures(payload, user)
        if result is None:
            return

        await self.channel_layer.group_send(
            self.group_name,
            {
                "type": "broadcast_motion_measures",
                "data": {
                    "motion_measures": result,
                    "timestamp": timestamp,
                },
            },
        )

    async def broadcast_motion_measures(self, event):
        await self.send(text_data=json.dumps(event["data"]))

    async def send_game_state(self, event):
        await self.send(text_data=event["message"])

    @database_sync_to_async
    def get_current_calculations(self):
        queryset = CombatCalculation.objects.filter(game=self.game_id)
        serialized_data = CombatCalculationSerializer(queryset, many=True).data
        # Initial load - no transformations applied
        for item in serialized_data:
            item["auto_transformed"] = False
        return serialized_data

    def apply_auto_transformations(self, item, original_calculation):
        """Apply automatic transformations to combat calculation data.
        Returns tuple of (item, was_transformed)."""
        was_transformed = False

        # Auto-set battle type based on war's naval strength
        war_id = item.get("war")
        if (
            war_id
            and original_calculation
            and war_id != original_calculation.war_id
        ):
            try:
                war = War.objects.get(id=war_id, game=self.game_id)
                new_land_battle = war.naval_strength == 0
                if item.get("land_battle") != new_land_battle:
                    item["land_battle"] = new_land_battle
                    was_transformed = True
            except War.DoesNotExist:
                pass

        # Auto-generate name based on priority: war > commander > legions > fleets > untitled
        name = "Untitled"
        if war_id:
            try:
                war = War.objects.get(id=war_id, game=self.game_id)
                name = war.name
            except War.DoesNotExist:
                pass
        elif item.get("commander"):
            try:
                commander = Senator.objects.get(id=item["commander"], game=self.game_id)
                name = commander.display_name
            except Senator.DoesNotExist:
                pass
        elif (item.get("regular_legions", 0) + item.get("veteran_legions", 0)) > 0:
            name = "Legions"
        elif item.get("fleets", 0) > 0:
            name = "Fleets"

        if item.get("name") != name:
            item["name"] = name
            was_transformed = True

        return item, was_transformed

    @database_sync_to_async
    def update_calculations(self, data):
        incoming_ids = {item.get("id") for item in data if item.get("id") is not None}

        existing_calculations = CombatCalculation.objects.filter(game=self.game_id)
        existing_ids = {calc.id for calc in existing_calculations}

        ids_to_delete = existing_ids - incoming_ids
        if ids_to_delete:
            CombatCalculation.objects.filter(id__in=ids_to_delete).delete()

        instance_mapping = {
            inst.id: inst for inst in existing_calculations if inst.id in incoming_ids
        }

        updated_instances = []
        transformed_ids = set()
        errors = []

        for item in data:
            calculation_id = item.get("id")
            original_calculation = None
            if calculation_id:
                try:
                    original_calculation = CombatCalculation.objects.get(
                        id=item.get("id")
                    )
                except CombatCalculation.DoesNotExist:
                    pass

            item, was_transformed = self.apply_auto_transformations(
                item, original_calculation
            )

            instance_id = item.get("id")
            if instance_id:
                # Update existing instance
                instance = instance_mapping.get(instance_id)
                if not instance:
                    errors.append(
                        {
                            "id": instance_id,
                            "error": "Instance not found or invalid game",
                        }
                    )
                    continue

                serializer = CombatCalculationSerializer(
                    instance, data=item, partial=True
                )
                if serializer.is_valid():
                    updated_instance = serializer.save()
                    updated_instances.append(updated_instance)
                    if was_transformed:
                        transformed_ids.add(updated_instance.id)
                else:
                    errors.append({"id": instance_id, "errors": serializer.errors})
            else:
                # Create new instance
                item["game"] = self.game_id
                serializer = CombatCalculationSerializer(data=item)
                if serializer.is_valid():
                    new_instance = serializer.save()
                    updated_instances.append(new_instance)
                    if was_transformed:
                        transformed_ids.add(new_instance.id)
                else:
                    errors.append({"id": None, "errors": serializer.errors})

        if errors:
            raise serializers.ValidationError(errors)

        # Serialize and add auto_transformed flag
        serialized_data = CombatCalculationSerializer(updated_instances, many=True).data
        for item in serialized_data:
            item["auto_transformed"] = item["id"] in transformed_ids

        return serialized_data

    @database_sync_to_async
    def update_motion_measures(self, payload, user):
        motion_id = payload.get("motion_id")
        incoming_measures = payload.get("measures", [])

        try:
            faction = Faction.objects.get(game=self.game_id, player=user)
        except Faction.DoesNotExist:
            return None

        valid_types = {choice[0] for choice in Measure.Type.choices}
        for entry in incoming_measures:
            if not isinstance(entry, dict) or entry.get("type") not in valid_types:
                return None

        with transaction.atomic():
            try:
                motion = Motion.objects.select_for_update().get(
                    id=motion_id, game=self.game_id
                )
            except Motion.DoesNotExist:
                return None

            if motion.status != Motion.Status.BUILDING:
                return None
            if motion.owner_id != faction.id:
                return None

            # Reject updates while any measure has a pending consent request
            if motion.measures.filter(
                consent_requested=True, consent_granted=False
            ).exists():
                return None

            # Snapshot consent state from old measures keyed by (type, params_json)
            import json
            old_consent = {}
            for m in motion.measures.all():
                if m.consented_senator_ids or m.consent_granted:
                    key = (m.type, json.dumps(m.parameters, sort_keys=True))
                    old_consent[key] = {
                        "consented_senator_ids": list(m.consented_senator_ids),
                        "consent_granted": m.consent_granted,
                    }

            motion.measures.all().delete()
            for position, entry in enumerate(incoming_measures):
                Measure.objects.create(
                    motion=motion,
                    type=entry["type"],
                    position=position,
                    parameters=entry.get("parameters", {}),
                )

            run_measure_pipeline(motion)

            # Restore consent state for unchanged measures
            if old_consent:
                for m in motion.measures.all():
                    key = (m.type, json.dumps(m.parameters, sort_keys=True))
                    if key in old_consent and m.consent_required:
                        saved = old_consent[key]
                        m.consented_senator_ids = saved["consented_senator_ids"]
                        m.consent_granted = saved["consent_granted"]
                        m.save(update_fields=["consented_senator_ids", "consent_granted"])

            recompute_state(int(self.game_id))

        send_game_state(int(self.game_id))

        measures = Measure.objects.filter(motion=motion).order_by("position")
        motion.refresh_from_db(fields=["available_measure_types"])
        return {
            "motion_id": motion_id,
            "measures": list(MeasureSerializer(measures, many=True).data),
            "available_measure_types": motion.available_measure_types,
        }

    @database_sync_to_async
    def get_active_motion_measures(self):
        motions = Motion.objects.filter(game=self.game_id).order_by("-id")
        active = (
            motions.filter(status=Motion.Status.VOTING).first()
            or motions.filter(status=Motion.Status.BUILDING).first()
        )
        if not active:
            return None
        measures = Measure.objects.filter(motion=active).order_by("position")
        return {
            "motion_id": active.id,
            "measures": list(MeasureSerializer(measures, many=True).data),
            "available_measure_types": active.available_measure_types,
        }
