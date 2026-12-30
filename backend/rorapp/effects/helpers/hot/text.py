def to_family_adjective(family_name: str) -> str:
    """Return the adjectival form of a Roman family name."""
    if family_name.endswith("us"):
        return family_name[:-2] + "an"
    return family_name
