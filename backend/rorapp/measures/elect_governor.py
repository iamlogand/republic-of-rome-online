from rorapp.measures.meta.measure_base import MeasureBase, ParameterSchema


class ElectGovernorMeasure(MeasureBase):

    class parameter_schema(ParameterSchema):
        province: int | None = None
        senator: int | None = None
