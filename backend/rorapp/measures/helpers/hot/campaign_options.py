def get_campaign_options_with_availability(
    campaigns, ineligibility_reasons
) -> list:
    """
    Returns option refs for all given campaigns with availability info.

    campaigns: iterable of Campaign objects
    ineligibility_reasons: callable(campaign) -> list[str]
      Returns a list of reasons why the campaign is ineligible.
      An empty list means the campaign is available.
    """
    result = []
    for c in campaigns:
        reasons = ineligibility_reasons(c)
        result.append({
            "id": c.id,
            "available": len(reasons) == 0,
            "reasons": reasons,
        })
    return result
