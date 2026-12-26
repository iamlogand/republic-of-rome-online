from django.contrib import messages
from django.db import transaction
from django.http import HttpResponsePermanentRedirect, HttpResponseRedirect
from django.shortcuts import redirect

from rorapp.engine import GameEngine
from rorapp.game_state.send_game_state import send_game_state
from rorapp.models import Game


def execute_effects_view(
    request, game_id: int
) -> HttpResponseRedirect | HttpResponsePermanentRedirect:
    with transaction.atomic():
        Game.objects.select_for_update().get(id=game_id)
        GameEngine.tick(game_id)
    send_game_state(game_id)
    messages.success(
        request,
        "Effects executed.",
    )
    return redirect("admin:rorapp_game_change", object_id=game_id)
