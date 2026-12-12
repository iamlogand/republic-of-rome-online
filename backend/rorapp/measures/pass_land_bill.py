from rorapp.measures.meta.measure_base import MeasureBase, ParameterSchema


class PassLandBillMeasure(MeasureBase):

    class parameter_schema(ParameterSchema):
        bill_type: str | None = None
        sponsor: int | None = None
        cosponsor: int | None = None
