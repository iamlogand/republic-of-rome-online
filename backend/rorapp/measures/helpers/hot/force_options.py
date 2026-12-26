def get_war_name_for_campaign(campaign_id, projection):
    """Look up the war name for a deployed force's campaign."""
    campaign = next(
        (c for c in projection.campaigns if c.id == campaign_id), None
    )
    if campaign:
        war = next(
            (w for w in projection.wars if w.id == campaign.war_id), None
        )
        if war:
            return war.name
    return "a campaign"


def get_force_options_with_availability(
    forces, ineligibility_reasons, extra_fields=None
) -> list:
    """
    Returns option refs for all given forces with availability info.

    forces: iterable of Legion or Fleet objects (already sorted)
    ineligibility_reasons: callable(force) -> list[str]
      Returns a list of reasons why the force is ineligible.
      An empty list means the force is available.
    extra_fields: optional callable(force) -> dict
      Additional fields to include in each option ref (e.g. campaign_id).
    """
    result = []
    for f in forces:
        reasons = ineligibility_reasons(f)
        entry = {
            "id": f.id,
            "available": len(reasons) == 0,
            "reasons": reasons,
        }
        if extra_fields:
            entry.update(extra_fields(f))
        result.append(entry)
    return result
