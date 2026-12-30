def senator_option(senator, **extra) -> dict:
    """Build a schema option dict for a senator select field."""
    option = {"value": senator.id, "object_class": "senator", "id": senator.id}
    if extra:
        option.update(extra)
    return option
