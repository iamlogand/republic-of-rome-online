from rorapp.measures.meta.measure_base import MeasureBase, ParameterSchema


class MajorProsecutionMeasure(MeasureBase):

    class parameter_schema(ParameterSchema):
        accused: int | None = None
        prosecutor: int | None = None
