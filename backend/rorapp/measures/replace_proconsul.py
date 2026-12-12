from rorapp.measures.meta.measure_base import MeasureBase, ParameterSchema


class ReplaceProconsulMeasure(MeasureBase):

    class parameter_schema(ParameterSchema):
        campaign: int | None = None
        new_commander: int | None = None
        master_of_horse: int | None = None
