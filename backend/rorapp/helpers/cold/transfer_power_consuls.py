from rorapp.helpers.cold.game_properties import is_military_crisis
from rorapp.helpers.cold.hrao import set_hrao
from rorapp.models import Game, Log, Senator


def _surrender_offices(senator: Senator) -> None:
    """End the terms that expire with the consular election (1.09.22)."""

    if any(
        senator.has_title(t)
        for t in (
            Senator.Title.ROME_CONSUL,
            Senator.Title.FIELD_CONSUL,
            Senator.Title.DICTATOR,
        )
    ):
        senator.add_title(Senator.Title.PRIOR_CONSUL)

    senator.remove_title(Senator.Title.ROME_CONSUL)
    senator.remove_title(Senator.Title.FIELD_CONSUL)
    senator.remove_title(Senator.Title.DICTATOR)
    senator.remove_title(Senator.Title.MASTER_OF_HORSE)
    senator.remove_title(Senator.Title.CENSOR)


def transfer_power_consuls(
    game_id: int, rome_consul_id: int, field_consul_id: int | None = None
) -> bool:
    game = Game.objects.get(id=game_id)
    senators = Senator.objects.filter(game=game_id, alive=True)

    # Clear existing offices (including Dictator/MoH from previous turn)
    for s in senators:
        _surrender_offices(s)
        s.remove_title(Senator.Title.HRAO)
        s.remove_title(Senator.Title.PRESIDING_MAGISTRATE)
        s.save()

    # Set Rome Consul
    rome_consul = senators.get(id=rome_consul_id)
    rome_consul.remove_status_item(Senator.StatusItem.INCOMING_CONSUL)
    rome_consul.remove_status_item(Senator.StatusItem.PREFERS_ROME_CONSUL)
    rome_consul.remove_status_item(Senator.StatusItem.PREFERS_FIELD_CONSUL)
    rome_consul.add_title(Senator.Title.ROME_CONSUL)
    rome_consul.add_title(Senator.Title.HRAO)
    rome_consul.add_title(Senator.Title.PRESIDING_MAGISTRATE)
    rome_consul.influence += 5
    rome_consul.save()

    # Set Field Consul
    if field_consul_id is not None:
        field_consul = senators.get(id=field_consul_id)
        field_consul.remove_status_item(Senator.StatusItem.INCOMING_CONSUL)
        field_consul.remove_status_item(Senator.StatusItem.PREFERS_ROME_CONSUL)
        field_consul.remove_status_item(Senator.StatusItem.PREFERS_FIELD_CONSUL)
        field_consul.add_title(Senator.Title.FIELD_CONSUL)
        field_consul.influence += 5
        field_consul.save()

    # Log
    if not rome_consul.faction:
        return False
    Log.create_object(
        game_id,
        f"{rome_consul.display_name} of {rome_consul.faction.display_name} took over as presiding magistrate and Rome Consul. {'He' if field_consul_id is None else 'Both consuls'} gained 5 influence.",
    )

    # Progress game — check if war situation warrants a Dictator
    game.phase = Game.Phase.SENATE
    game.sub_phase = (
        Game.SubPhase.DICTATOR_APPOINTMENT
        if is_military_crisis(game)
        else Game.SubPhase.CENSOR_ELECTION
    )
    game.save()
    return True


def continue_without_consuls(game_id: int) -> None:
    """
    Carry on with the senate after both incoming consuls have died. The office
    was filled, so there is no other consular election this turn (1.09.173).
    """

    senators = list(Senator.objects.filter(game=game_id, alive=True))
    for s in senators:
        _surrender_offices(s)
    Senator.objects.bulk_update(senators, ["titles"])

    Log.create_object(
        game_id,
        "Both new consuls died before taking office. No other consuls can be elected this turn.",
    )
    set_hrao(game_id, transfer_presiding_magistrate=True)

    game = Game.objects.get(id=game_id)
    game.interrupted_sub_phase = (
        Game.SubPhase.DICTATOR_ELECTION
        if is_military_crisis(game)
        else Game.SubPhase.CENSOR_ELECTION
    )
    game.save()
