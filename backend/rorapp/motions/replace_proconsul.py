from rorapp.motions.meta.motion_base import MotionBase, ParameterSchema


class ReplaceProconsulMotion(MotionBase):

    class parameter_schema(ParameterSchema):
        campaign: int | None = None
        new_commander: int | None = None
        master_of_horse: int | None = None
