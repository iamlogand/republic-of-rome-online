from rorapp.motions.meta.motion_base import MotionBase, ParameterSchema


class RaiseForcesMotion(MotionBase):

    class parameter_schema(ParameterSchema):
        legion_count: int | None = None
        fleet_count: int | None = None
