from rorapp.measures.meta.measure_base import MeasureBase, ParameterSchema


class AwardConcessionMeasure(MeasureBase):

    class parameter_schema(ParameterSchema):
        concession: str | None = None
        senator: int | None = None
