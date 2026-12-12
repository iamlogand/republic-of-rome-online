from rorapp.measures.meta.measure_base import MeasureBase, ParameterSchema


class ElectConsulsMeasure(MeasureBase):

    class parameter_schema(ParameterSchema):
        consul_1: int | None = None
        consul_2: int | None = None
