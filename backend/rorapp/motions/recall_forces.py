from rorapp.motions.meta.motion_base import MotionBase, ParameterSchema


class RecallForcesMotion(MotionBase):

    class parameter_schema(ParameterSchema):
        campaign: int | None = None
        recall_commander: bool | None = None
        legion_ids: list[int] | None = None
        fleet_ids: list[int] | None = None
