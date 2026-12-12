from rorapp.motions.meta.motion_base import MotionBase, ParameterSchema


class MinorProsecutionMotion(MotionBase):

    class parameter_schema(ParameterSchema):
        accused: int | None = None
        prosecutor: int | None = None
        reason: str | None = None
