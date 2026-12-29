from rorapp.models import Faction, Motion, Senator


def faction_has_tribune(faction, senators) -> bool:
    """True if faction has a tribune card or any senator in the faction has a free tribune."""
    if faction.has_card("tribune"):
        return True
    return any(
        s.has_status_item(Senator.StatusItem.FREE_TRIBUNE)
        for s in senators
        if s.faction_id == faction.id
    )


def spend_tribune(game_id: int, faction_id: int) -> Senator | None:
    """Return the senator providing a free tribune, or None when spending a card."""
    senators = list(Senator.objects.filter(game_id=game_id, faction_id=faction_id))
    for senator in senators:
        if senator.has_status_item(Senator.StatusItem.FREE_TRIBUNE):
            senator.remove_status_item(Senator.StatusItem.FREE_TRIBUNE)
            senator.save()
            return senator
    faction = Faction.objects.get(game=game_id, id=faction_id)
    faction.remove_card("tribune")
    faction.save()
    return None


def transfer_draft(motion: Motion, owner: Faction, *, via_tribune: bool) -> None:
    from rorapp.engine.measure_pipeline import run_measure_pipeline

    # A new proposer starts with a clean draft, including all consent requests.
    motion.measures.all().delete()
    motion.owner = owner
    motion.proposed_via_tribune = via_tribune
    motion.save(update_fields=["owner", "proposed_via_tribune"])
    run_measure_pipeline(motion)
