from rorapp.motions.meta.motion_base import MotionBase, ParameterSchema


class ElectDictatorMotion(MotionBase):

    class parameter_schema(ParameterSchema):
        senator: int | None = None
