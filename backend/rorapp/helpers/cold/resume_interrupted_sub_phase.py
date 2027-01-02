from django.db import models

from rorapp.classes.faction_status_item import FactionStatusItem
from rorapp.helpers.cold.transfer_power_consuls import transfer_power_consuls
from rorapp.models import Faction, Game, Senator


def resume_interrupted_sub_phase(game_id: int) -> None:
    """
    Return the senate to the business that an assassination interrupted, and
    skip past any sub-phase the deaths have made impossible.
    """

    game = Game.objects.get(id=game_id)
    game.assassination_roll_result = None
    game.assassination_roll_modifier = 0
    game.bodyguard_rerolls_remaining = 0

    # A trial still on the queue holds the floor; the proposal the first one
    # suspended only returns once every trial has been resolved (1.09.74)
    if game.special_major_prosecutions:
        game.sub_phase = Game.SubPhase.SPECIAL_MAJOR_PROSECUTION
        game.save()
        return

    game.sub_phase = game.interrupted_sub_phase
    game.interrupted_sub_phase = ""

    # With no consuls left to appoint a Dictator, the senate may elect one (1.09.3)
    if game.sub_phase == Game.SubPhase.DICTATOR_APPOINTMENT:
        consuls = Senator.objects.filter(
            game=game_id, alive=True,
        ).filter(
            models.Q(titles__contains=Senator.Title.ROME_CONSUL.value)
            | models.Q(titles__contains=Senator.Title.FIELD_CONSUL.value)
        )
        suggested = list(Senator.objects.filter(
            game=game_id, alive=True,
            status_items__contains=Senator.StatusItem.SUGGESTED_DICTATOR.value,
        ))
        factions = list(Faction.objects.filter(game=game_id))
        if not consuls:
            game.sub_phase = Game.SubPhase.DICTATOR_ELECTION
            for senator in suggested:
                senator.remove_status_item(Senator.StatusItem.SUGGESTED_DICTATOR)
            Senator.objects.bulk_update(suggested, ["status_items"])
            for faction in factions:
                faction.remove_status_item(FactionStatusItem.DONE)
                faction.remove_status_item(FactionStatusItem.SKIPPED)
        elif not suggested:
            # A dead suggestion no longer counts as a consul's decision.
            for faction in factions:
                faction.remove_status_item(FactionStatusItem.DONE)
        Faction.objects.bulk_update(factions, ["status_items"])

    # If returning to MoH appointment but the Dictator is dead, skip ahead.
    if game.sub_phase == Game.SubPhase.MASTER_OF_HORSE_APPOINTMENT:
        has_dictator = Senator.objects.filter(
            game=game_id, alive=True, titles__contains=Senator.Title.DICTATOR.value
        ).exists()
        if not has_dictator:
            game.sub_phase = Game.SubPhase.CENSOR_ELECTION

    # If returning to consular election with only one incoming consul,
    # the survivor automatically becomes Rome Consul.
    if game.sub_phase == Game.SubPhase.CONSULAR_ELECTION:
        incoming = list(Senator.objects.filter(
            game=game_id, alive=True,
            status_items__contains=Senator.StatusItem.INCOMING_CONSUL.value,
        ))
        if len(incoming) == 1:
            game.save()
            transfer_power_consuls(game_id, incoming[0].id)
            return

    game.save()
