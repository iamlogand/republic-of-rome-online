from rorapp.motions.meta.motion_base import MotionBase, ParameterSchema


class MajorProsecutionMotion(MotionBase):

    class parameter_schema(ParameterSchema):
        accused: int | None = None
        prosecutor: int | None = None
