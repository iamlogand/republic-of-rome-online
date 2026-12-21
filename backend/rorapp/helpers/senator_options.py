def get_senator_options_with_availability(senators, ineligibility_reasons) -> list:
    """
    Returns option refs for all living faction senators.

    ineligibility_reasons: callable(senator) -> list[str]
      Returns a list of reasons why the senator is ineligible.
      An empty list means the senator is available.
    """
    result = []
    for s in sorted(
        (s for s in senators if s.alive and s.faction_id),
        key=lambda s: s.family_name,
    ):
        reasons = ineligibility_reasons(s)
        result.append({
            "id": s.id,
            "available": len(reasons) == 0,
            "reasons": reasons,
        })
    return result
