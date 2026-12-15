from django.db import transaction
from rest_framework import viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import NotFound, PermissionDenied
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from rorapp.game_state.game_state_projection import GameStateProjection
from rorapp.game_state.game_state_snapshot import GameStateSnapshot
from rorapp.game_state.send_game_state import send_game_state
from rorapp.measures.meta.pipeline import run_pipeline
from rorapp.measures.meta.registry import measure_registry
from rorapp.models import Faction, Game, Measure, Motion


class MotionMeasuresViewSet(viewsets.ViewSet):

    permission_classes = [IsAuthenticated]

    @action(detail=True, methods=["put"])
    @transaction.atomic
    def update_measures(self, request, game_id: int, motion_id: int) -> Response:
        try:
            game = Game.objects.select_for_update().get(id=game_id)
        except Game.DoesNotExist:
            raise NotFound("Game not found")

        try:
            faction = Faction.objects.get(game=game, player=request.user)
        except Faction.DoesNotExist:
            raise NotFound("Faction not found")

        try:
            motion = Motion.objects.get(id=motion_id, game=game)
        except Motion.DoesNotExist:
            raise NotFound("Motion not found")

        if motion.status != Motion.Status.BUILDING:
            return Response(
                {"message": "Motion is not being built"}, status=400
            )

        if motion.owner_id != faction.id:
            raise PermissionDenied("Only the proposing faction can edit measures")

        incoming_measures = request.data.get("measures")
        if not isinstance(incoming_measures, list):
            return Response(
                {"message": "measures must be a list"}, status=400
            )

        # Validate all measure types
        valid_types = {choice[0] for choice in Measure.Type.choices}
        for entry in incoming_measures:
            if not isinstance(entry, dict) or "type" not in entry:
                return Response(
                    {"message": "Each measure must have a type"}, status=400
                )
            if entry["type"] not in valid_types:
                return Response(
                    {"message": f"Invalid measure type: {entry['type']}"}, status=400
                )

        # Validate measure availability by projecting each in order
        snapshot = GameStateSnapshot(motion.game_id)
        projection = GameStateProjection(snapshot)
        for entry in incoming_measures:
            measure_cls = measure_registry.get(entry["type"])
            if not measure_cls:
                return Response(
                    {"message": f"Unknown measure type: {entry['type']}"}, status=400
                )
            available, reasons = measure_cls.is_available(projection)
            if not available:
                return Response(
                    {"message": f"Measure type not available: {entry['type']}. {'. '.join(reasons)}"},
                    status=400,
                )
            options = measure_cls.get_options(projection)
            sanitized = measure_cls.sanitize(options, entry.get("parameters", {}))
            errors = measure_cls.validate(projection, sanitized)
            if not errors:
                measure_cls.project(projection, sanitized)

        # Delete all existing measures and recreate from scratch
        motion.measures.all().delete()

        for position, entry in enumerate(incoming_measures):
            Measure.objects.create(
                motion=motion,
                type=entry["type"],
                position=position,
                parameters=entry.get("parameters", {}),
            )

        run_pipeline(motion)
        send_game_state(game.id)

        return Response({"message": "Measures updated"}, status=200)
