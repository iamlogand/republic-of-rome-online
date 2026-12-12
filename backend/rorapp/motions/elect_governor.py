from rorapp.motions.meta.motion_base import MotionBase, ParameterSchema


class ElectGovernorMotion(MotionBase):

    class parameter_schema(ParameterSchema):
        province: int | None = None
        senator: int | None = None
