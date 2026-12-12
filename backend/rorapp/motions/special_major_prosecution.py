from rorapp.motions.meta.motion_base import MotionBase, ParameterSchema


class SpecialMajorProsecutionMotion(MotionBase):

    class parameter_schema(ParameterSchema):
        accused: int | None = None
