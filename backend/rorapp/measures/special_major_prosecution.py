from rorapp.measures.meta.measure_base import MeasureBase, ParameterSchema


class SpecialMajorProsecutionMeasure(MeasureBase):

    class parameter_schema(ParameterSchema):
        accused: int | None = None
