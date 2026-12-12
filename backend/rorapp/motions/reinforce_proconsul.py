from rorapp.motions.meta.motion_base import MotionBase, ParameterSchema


class ReinforceProconsulMotion(MotionBase):

    class parameter_schema(ParameterSchema):
        campaign: int | None = None
        legion_ids: list[int] | None = None
        fleet_ids: list[int] | None = None
