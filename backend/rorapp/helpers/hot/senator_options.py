def get_senator_options_with_availability(
    senators, ineligibility_reasons, *, include_unaligned=False
) -> list:
    """
    Returns option refs for living faction senators and optionally unaligned senators.

    ineligibility_reasons: callable(senator) -> list[str]
      Returns a list of reasons why the senator is ineligible.
      An empty list means the senator is available.
    """
    result = []
    for s in sorted(
        (s for s in senators if s.alive and (include_unaligned or s.faction_id)),
        key=lambda s: s.family_name,
    ):
        reasons = ineligibility_reasons(s)
        result.append({
            "id": s.id,
            "available": len(reasons) == 0,
            "reasons": reasons,
        })
    return result
