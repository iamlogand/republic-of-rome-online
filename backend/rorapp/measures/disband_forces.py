from rorapp.measures.meta.measure_base import MeasureBase, ParameterSchema


class DisbandForcesMeasure(MeasureBase):

    class parameter_schema(ParameterSchema):
        legion_ids: list[int] | None = None
        fleet_ids: list[int] | None = None
