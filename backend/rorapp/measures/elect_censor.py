from rorapp.measures.meta.measure_base import MeasureBase, ParameterSchema


class ElectCensorMeasure(MeasureBase):

    class parameter_schema(ParameterSchema):
        senator: int | None = None
