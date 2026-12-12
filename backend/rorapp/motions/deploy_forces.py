from rorapp.motions.meta.motion_base import MotionBase, ParameterSchema


class DeployForcesMotion(MotionBase):

    class parameter_schema(ParameterSchema):
        commander: int | None = None
        master_of_horse: int | None = None
        legion_ids: list[int] | None = None
        fleet_ids: list[int] | None = None
        war: int | None = None
