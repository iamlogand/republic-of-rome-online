from rorapp.measures.meta.measure_base import MeasureBase, ParameterSchema


class DeployForcesMeasure(MeasureBase):

    class parameter_schema(ParameterSchema):
        commander: int | None = None
        master_of_horse: int | None = None
        legion_ids: list[int] | None = None
        fleet_ids: list[int] | None = None
        war: int | None = None
