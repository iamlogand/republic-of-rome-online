from contextlib import nullcontext
from typing import Optional

from django.conf import settings
from django.db import transaction
from rest_framework import viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import NotFound
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from rorapp.views.helpers.hot.analytics import capture_user_active
from rorapp.classes.random_resolver import RandomResolver, RealRandomResolver
from rorapp.engine import submit_action as engine_submit_action
from rorapp.game_state.send_game_state import send_game_state
from rorapp.models import AvailableAction, Faction, Game
from rorapp.views.helpers.hot.resolver_cache import fake_resolver_from_cache


class SubmitActionViewSet(viewsets.ViewSet):

    permission_classes = [IsAuthenticated]

    @action(detail=True, methods=["post"])
    @transaction.atomic
    def submit_action(
        self,
        request,
        game_id: int,
        action_id: int,
        random_resolver: Optional[RandomResolver] = None,
    ) -> Response:

        # Validation
        try:
            # Lock the game row to ensure all actions for this game are processed sequentially
            game = Game.objects.select_for_update().get(id=game_id)
        except Game.DoesNotExist:
            raise NotFound("Game not found")
        try:
            faction = Faction.objects.get(game=game, player=request.user)
        except Faction.DoesNotExist:
            raise NotFound("Faction not found")
        try:
            available_action = AvailableAction.objects.get(
                id=action_id, game=game, faction=faction
            )
        except AvailableAction.DoesNotExist:
            raise NotFound("Available action not found")

        resolver_context = (
            fake_resolver_from_cache(game_id)
            if settings.TEST_ENDPOINTS_ENABLED
            else nullcontext(None)
        )
        with resolver_context as cached_resolver:
            if random_resolver is None:
                random_resolver = cached_resolver or RealRandomResolver()

            # Merge context into selection data so execute() can access it
            selection_data = dict(request.data)
            selection_data.update(available_action.context)

            result = engine_submit_action(
                game.id,
                faction.id,
                available_action.base_name,
                selection_data,
                random_resolver,
            )
            if not result.success:
                return Response(
                    {"message": result.message},
                    status=400,
                )

            transaction.on_commit(lambda: send_game_state(game.id))

        capture_user_active(request)
        return Response({"message": "Action submitted"}, status=200)
