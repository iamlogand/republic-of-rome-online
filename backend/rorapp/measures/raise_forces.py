from rorapp.measures.meta.measure_base import MeasureBase, ParameterSchema


class RaiseForcesMeasure(MeasureBase):

    class parameter_schema(ParameterSchema):
        legion_count: int | None = None
        fleet_count: int | None = None
