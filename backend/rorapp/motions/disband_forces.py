from rorapp.motions.meta.motion_base import MotionBase, ParameterSchema


class DisbandForcesMotion(MotionBase):

    class parameter_schema(ParameterSchema):
        legion_ids: list[int] | None = None
        fleet_ids: list[int] | None = None
