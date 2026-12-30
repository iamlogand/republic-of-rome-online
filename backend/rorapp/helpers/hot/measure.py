from rorapp.models.measure import Measure


def measure_description(measure: Measure, game_id: int) -> str:
    """Compute a human-readable description for a measure."""
    from rorapp.measures.meta.registry import measure_registry

    measure_cls = measure_registry.get(measure.type)
    if measure_cls:
        try:
            return measure_cls.get_description(game_id, measure.parameters)
        except Exception:
            pass
    return ""


def canonical_parameters(measure: Measure) -> dict:
    """Compute canonical (normalized) parameters for a measure.

    For most measure types this returns the raw parameters unchanged.
    For types that define a ``canonical_params`` class method (e.g. elect
    consuls, where the consul pair order is irrelevant), it normalizes the
    parameters so that logically equivalent measures produce identical dicts.
    """
    from rorapp.measures.meta.registry import measure_registry

    measure_cls = measure_registry.get(measure.type)
    if measure_cls and hasattr(measure_cls, "canonical_params"):
        return measure_cls.canonical_params(measure.parameters)
    return measure.parameters
