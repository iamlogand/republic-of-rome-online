from rorapp.motions.meta.motion_base import MotionBase, ParameterSchema


class ElectConsulsMotion(MotionBase):

    class parameter_schema(ParameterSchema):
        consul_1: int | None = None
        consul_2: int | None = None
