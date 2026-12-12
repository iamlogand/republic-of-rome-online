from rorapp.measures.meta.measure_base import MeasureBase, ParameterSchema


class RecallForcesMeasure(MeasureBase):

    class parameter_schema(ParameterSchema):
        campaign: int | None = None
        recall_commander: bool | None = None
        legion_ids: list[int] | None = None
        fleet_ids: list[int] | None = None
